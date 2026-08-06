import json

import pytest

from src.services.contacts_service import ContactsService


@pytest.fixture
def contacts_file(tmp_path):
    path = tmp_path / "contacts.json"
    path.write_text(json.dumps({"john": {"email": "john@example.com"}}))
    return str(path)


def test_resolve_email_case_insensitive(contacts_file):
    service = ContactsService(contacts_file)
    assert service.resolve_email("John") == "john@example.com"
    assert service.resolve_email("JOHN") == "john@example.com"


def test_resolve_email_missing_contact_returns_none(contacts_file):
    service = ContactsService(contacts_file)
    assert service.resolve_email("Unknown Person") is None


def test_resolve_email_none_name_returns_none(contacts_file):
    service = ContactsService(contacts_file)
    assert service.resolve_email(None) is None


def test_add_contact_persists(contacts_file):
    service = ContactsService(contacts_file)
    service.add_contact("Alice", "alice@example.com")

    reloaded = ContactsService(contacts_file)
    assert reloaded.resolve_email("alice") == "alice@example.com"


def test_missing_file_starts_empty(tmp_path):
    missing_path = str(tmp_path / "does_not_exist.json")
    service = ContactsService(missing_path)
    assert service.resolve_email("john") is None
