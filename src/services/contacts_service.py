"""
Contact resolution service.

ASSUMPTION (documented in docs/architecture.md): the assistant does not have
access to a live CRM in this project, so attendee names are resolved against
a simple local JSON contact book (config/contacts.json). In a production
deployment this would be swapped for a CRM/HRIS lookup (HubSpot, Google
Contacts, Workspace Directory API, etc.) behind the same interface.
"""

import json
import os

from src.utils.logger import get_logger

logger = get_logger(__name__)


class ContactNotFoundError(Exception):
    pass


class ContactsService:
    def __init__(self, contacts_file: str):
        self._contacts_file = contacts_file
        self._contacts = self._load()

    def _load(self) -> dict:
        if not os.path.exists(self._contacts_file):
            logger.warning("Contacts file not found at %s; starting empty", self._contacts_file)
            return {}
        with open(self._contacts_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Normalize keys to lowercase for case-insensitive lookup
        return {k.lower(): v for k, v in data.items()}

    def resolve_email(self, name: str | None) -> str | None:
        if not name:
            return None
        key = name.strip().lower()
        contact = self._contacts.get(key)
        if not contact:
            return None
        return contact.get("email")

    def add_contact(self, name: str, email: str) -> None:
        self._contacts[name.strip().lower()] = {"email": email}
        self._persist()

    def _persist(self) -> None:
        os.makedirs(os.path.dirname(self._contacts_file) or ".", exist_ok=True)
        with open(self._contacts_file, "w", encoding="utf-8") as f:
            json.dump(self._contacts, f, indent=2)
