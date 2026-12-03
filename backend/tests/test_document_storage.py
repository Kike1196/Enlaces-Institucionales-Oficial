"""Database-backed storage and document validation tests."""
import base64
from unittest import TestCase

from fastapi import HTTPException

from app import document_storage as storage
from app.initial_registration import merge_files
from app.document_validation import validate_document


class DocumentStorageTest(TestCase):
    def test_store_bytes_returns_content_readable_from_database_record(self):
        item = storage.store_bytes(b"%PDF-test")
        self.assertEqual(item["bucket"], "postgres-local")
        self.assertEqual(storage.read_bytes(item["content"]), b"%PDF-test")
        self.assertTrue(item["key"])

    def test_missing_database_content_returns_not_found(self):
        with self.assertRaises(HTTPException) as missing:
            storage.read_bytes(None)
        self.assertEqual(missing.exception.status_code, 404)

    def test_registration_annexes_remain_base64_in_postgresql(self):
        data = {"identificacion.nombre": "Ejemplo"}
        existing = {"principal.rfc": {"name": "rfc.pdf", "size": 9, "tipo": "application/pdf",
                                      "data": base64.b64encode(b"%PDF-test").decode()}}
        self.assertEqual(merge_files(data, existing, {}), existing)
        with self.assertRaises(HTTPException):
            merge_files(data, {"principal.rfc": {**existing["principal.rfc"], "size": 21 * 1024 * 1024}}, {})
        changed = merge_files(data, existing, {"principal.rfc": {"name": "new.pdf", "data": base64.b64encode(b"%PDF-new").decode()}})
        self.assertEqual(base64.b64decode(changed["principal.rfc"]["data"]), b"%PDF-new")

    def test_rejects_disguised_archive_and_unsafe_filename(self):
        for name, content in (("fake.docx", b"PK fake"), ("../plan.pdf", b"%PDF-test"), ("plan.pdf\r\n", b"%PDF-test")):
            with self.assertRaises(HTTPException):
                validate_document(name, content)
