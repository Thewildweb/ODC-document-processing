"""Main CPU worker: watches MinIO folders and processes PDFs."""
import os
import sys
import time
import json
import logging
from datetime import datetime
from typing import List, Optional
from pathlib import Path

from minio import Minio
from minio.error import S3Error

from .extract import extract_text
from .tables import extract_tables
from .ner import extract_entities
from .router import detect_sections
from .models import ProcessingResult

# Configure logging
logging.basicConfig(
    level=os.getenv('LOG_LEVEL', 'INFO'),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Processes PDFs from MinIO inbox folders."""

    def __init__(
        self,
        minio_endpoint: str,
        minio_access_key: str,
        minio_secret_key: str,
        projects: List[str],
        poll_interval: int = 10
    ):
        """
        Initialize document processor.

        Args:
            minio_endpoint: MinIO server endpoint
            minio_access_key: MinIO access key
            minio_secret_key: MinIO secret key
            projects: List of projects to watch
            poll_interval: Polling interval in seconds
        """
        self.minio_client = Minio(
            minio_endpoint,
            access_key=minio_access_key,
            secret_key=minio_secret_key,
            secure=False  # Use HTTP for local dev
        )
        self.projects = projects
        self.poll_interval = poll_interval
        self.bucket = 'documents'

        logger.info(f"Initialized DocumentProcessor for projects: {projects}")
        self._ensure_bucket_exists()

    def _ensure_bucket_exists(self):
        """Ensure the documents bucket exists."""
        try:
            if not self.minio_client.bucket_exists(self.bucket):
                logger.info(f"Creating bucket: {self.bucket}")
                self.minio_client.make_bucket(self.bucket)
        except S3Error as e:
            logger.error(f"Failed to check/create bucket: {e}")

    def _list_inbox_files(self, project: str) -> List[str]:
        """
        List PDF files in project inbox folder.

        Args:
            project: Project name

        Returns:
            List of object names in inbox
        """
        prefix = f'{project}/inbox/'
        objects = []

        try:
            for obj in self.minio_client.list_objects(self.bucket, prefix=prefix):
                if obj.object_name.lower().endswith('.pdf'):
                    objects.append(obj.object_name)
        except S3Error as e:
            logger.error(f"Failed to list objects in {prefix}: {e}")

        return objects

    def _get_object(self, object_name: str) -> Optional[bytes]:
        """
        Download object from MinIO.

        Args:
            object_name: Object key

        Returns:
            Object content as bytes, or None on error
        """
        try:
            response = self.minio_client.get_object(self.bucket, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except S3Error as e:
            logger.error(f"Failed to download {object_name}: {e}")
            return None

    def _put_object(self, object_name: str, data: bytes, content_type: str = 'application/octet-stream'):
        """
        Upload object to MinIO.

        Args:
            object_name: Object key
            data: Object content
            content_type: MIME type
        """
        from io import BytesIO
        try:
            self.minio_client.put_object(
                self.bucket,
                object_name,
                BytesIO(data),
                length=len(data),
                content_type=content_type
            )
        except S3Error as e:
            logger.error(f"Failed to upload {object_name}: {e}")
            raise

    def _move_object(self, source: str, dest: str):
        """
        Move object within bucket.

        Args:
            source: Source object key
            dest: Destination object key
        """
        try:
            # Copy to destination
            self.minio_client.copy_object(
                self.bucket,
                dest,
                f'{self.bucket}/{source}'
            )
            # Delete source
            self.minio_client.remove_object(self.bucket, source)
            logger.debug(f"Moved {source} to {dest}")
        except S3Error as e:
            logger.error(f"Failed to move {source} to {dest}: {e}")
            raise

    def process_pdf(self, project: str, object_name: str) -> Optional[ProcessingResult]:
        """
        Process a single PDF file.

        Args:
            project: Project name
            object_name: MinIO object key

        Returns:
            ProcessingResult or None on error
        """
        logger.info(f"Processing {object_name}")
        start_time = time.time()

        # Download PDF
        pdf_bytes = self._get_object(object_name)
        if pdf_bytes is None:
            return None

        # Extract document ID from filename
        filename = Path(object_name).name
        document_id = Path(filename).stem

        try:
            # Extract text
            extraction_result = extract_text(pdf_bytes)

            # Extract tables
            tables = extract_tables(pdf_bytes)

            # Extract entities from markdown
            entities = extract_entities(extraction_result.markdown)

            # Detect sections for LLM
            sections = detect_sections(extraction_result.markdown, project)

            # Build result
            processing_time = int((time.time() - start_time) * 1000)

            result = ProcessingResult(
                project=project,
                document_id=document_id,
                source_url='',  # TODO: add source URL from metadata
                filename=filename,
                markdown=extraction_result.markdown,
                page_count=extraction_result.page_count,
                extraction_method=extraction_result.extraction_method,
                is_scanned=extraction_result.is_scanned,
                entities=entities,
                tables=tables,
                sections_for_llm=sections,
                processing_time_ms=processing_time
            )

            logger.info(
                f"Processed {filename}: {extraction_result.page_count} pages, "
                f"{len(entities)} entities, {len(tables)} tables, "
                f"{len(sections)} LLM sections, time={processing_time}ms"
            )

            return result

        except Exception as e:
            logger.error(f"Failed to process {object_name}: {e}", exc_info=True)
            return None

    def save_results(self, result: ProcessingResult):
        """
        Save processing results to MinIO.

        Writes:
        - {project}/processed/{id}.json - Full result as JSON
        - {project}/processed/{id}.md - Markdown text
        """
        project = result.project
        doc_id = result.document_id

        # Save JSON
        json_data = result.model_dump_json(indent=2).encode('utf-8')
        self._put_object(
            f'{project}/processed/{doc_id}.json',
            json_data,
            'application/json'
        )

        # Save markdown
        md_data = result.markdown.encode('utf-8')
        self._put_object(
            f'{project}/processed/{doc_id}.md',
            md_data,
            'text/markdown'
        )

        # Save NDJSON for ClickHouse (enriched folder for now, will be used by GPU worker later)
        ndjson_lines = []
        ndjson_lines.append(result.to_ndjson_documents())
        ndjson_lines.extend(result.to_ndjson_entities())
        ndjson_lines.extend(result.to_ndjson_tables())

        ndjson_data = '\n'.join(ndjson_lines).encode('utf-8')
        self._put_object(
            f'{project}/enriched/{doc_id}.ndjson',
            ndjson_data,
            'application/x-ndjson'
        )

        logger.info(f"Saved results for {doc_id}")

    def process_inbox(self, project: str):
        """
        Process all PDFs in project inbox.

        Args:
            project: Project name
        """
        inbox_files = self._list_inbox_files(project)

        if not inbox_files:
            return

        logger.info(f"Found {len(inbox_files)} PDFs in {project}/inbox/")

        for object_name in inbox_files:
            try:
                # Process PDF
                result = self.process_pdf(project, object_name)

                if result is None:
                    logger.error(f"Failed to process {object_name}, skipping")
                    continue

                # Save results
                self.save_results(result)

                # Move PDF to done folder
                filename = Path(object_name).name
                self._move_object(
                    object_name,
                    f'{project}/done/{filename}'
                )

                logger.info(f"Completed processing {object_name}")

            except Exception as e:
                logger.error(f"Error processing {object_name}: {e}", exc_info=True)

    def run(self):
        """Main processing loop."""
        logger.info("Starting document processor")

        while True:
            try:
                for project in self.projects:
                    self.process_inbox(project)

                # Sleep before next poll
                time.sleep(self.poll_interval)

            except KeyboardInterrupt:
                logger.info("Shutting down")
                break
            except Exception as e:
                logger.error(f"Unexpected error in main loop: {e}", exc_info=True)
                time.sleep(self.poll_interval)


def main():
    """Entry point."""
    # Load configuration from environment
    minio_endpoint = os.getenv('MINIO_ENDPOINT', 'localhost:9000')
    minio_access_key = os.getenv('MINIO_ACCESS_KEY', 'minioadmin')
    minio_secret_key = os.getenv('MINIO_SECRET_KEY', 'minioadmin')
    projects = os.getenv('PROJECTS', 'aanbestedingen,insolventies,subsidies,jaarstukken').split(',')
    poll_interval = int(os.getenv('POLL_INTERVAL', '10'))

    # Create and run processor
    processor = DocumentProcessor(
        minio_endpoint=minio_endpoint,
        minio_access_key=minio_access_key,
        minio_secret_key=minio_secret_key,
        projects=projects,
        poll_interval=poll_interval
    )

    processor.run()


if __name__ == '__main__':
    main()
