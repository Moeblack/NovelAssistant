from __future__ import annotations

"""
MongoDB JSON Schema validators and initialization helpers for this project.

This module defines JSON Schema validators for the two main collections:
- chapters
- world_states

And provides an `ensure_collections` helper to create/update validators and
indexes idempotently.
"""

from typing import Any, Dict

from pymongo.database import Database
from pymongo import ASCENDING, DESCENDING


def chapters_schema() -> Dict[str, Any]:
    """Return a MongoDB `$jsonSchema` for the `chapters` collection.

    Note: This schema intentionally focuses on core shape and types rather than
    exhaustively validating every nested field, to avoid drift and ensure
    compatibility across Mongo versions.
    """
    return {
        "bsonType": "object",
        "required": [
            "volume_id",
            "chapter_number",
            "title",
            "core",
            "pacing",
        ],
        "properties": {
            "volume_id": {"bsonType": "string"},
            "chapter_number": {"bsonType": "int"},
            "title": {"bsonType": "string"},
            "core": {
                "bsonType": "object",
                "required": ["summary", "emotional_tone", "characters"],
                "properties": {
                    "summary": {"bsonType": "string"},
                    "emotional_tone": {"bsonType": "string"},
                    "characters": {
                        "bsonType": "array",
                        "items": {
                            "bsonType": "object",
                            "required": [
                                "name",
                                "psychological_reason",
                                "objective_reason",
                            ],
                            "properties": {
                                "name": {"bsonType": "string"},
                                "psychological_reason": {"bsonType": "string"},
                                "objective_reason": {"bsonType": "string"},
                            },
                        },
                    },
                },
            },
            "pacing": {
                "bsonType": "object",
                "required": [
                    "red_bar_score",
                    "red_bar_evidence",
                    "blue_bar_score",
                    "blue_bar_evidence",
                ],
                "properties": {
                    "red_bar_score": {
                        "bsonType": "int",
                        "minimum": -5,
                        "maximum": 5,
                    },
                    "red_bar_evidence": {"bsonType": "string"},
                    "blue_bar_score": {
                        "bsonType": "int",
                        "minimum": -5,
                        "maximum": 5,
                    },
                    "blue_bar_evidence": {"bsonType": "string"},
                },
            },
            "extensions": {
                "bsonType": ["object", "null"],
                "properties": {
                    "highlights": {
                        "bsonType": "array",
                        "items": {"bsonType": "string"},
                    },
                    # Allow arbitrary key objects for forward-compatibility
                    "new_info": {"bsonType": "array"},
                    "plot_events": {"bsonType": "array"},
                },
            },
        },
        "additionalProperties": True,
    }


def world_states_schema() -> Dict[str, Any]:
    """Return a MongoDB `$jsonSchema` for the `world_states` collection."""
    return {
        "bsonType": "object",
        "required": [
            "volume_id",
            "chapter_number",
            "knowledge_base",
            "active_plot_threads",
        ],
        "properties": {
            "volume_id": {"bsonType": "string"},
            "chapter_number": {"bsonType": "int"},
            "knowledge_base": {
                "bsonType": "object",
                # Modelled as dictionary of Secret by id
                "additionalProperties": {
                    "bsonType": "object",
                    "required": ["fact", "known_by", "unknown_to"],
                    "properties": {
                        "fact": {"bsonType": "string"},
                        "known_by": {
                            "bsonType": "array",
                            "items": {"bsonType": "string"},
                        },
                        "unknown_to": {
                            "bsonType": "array",
                            "items": {"bsonType": "string"},
                        },
                    },
                },
            },
            "active_plot_threads": {
                "bsonType": "array",
                "items": {
                    "bsonType": "object",
                    "required": ["name", "status", "start_chapter"],
                    "properties": {
                        "name": {"bsonType": "string"},
                        "status": {"bsonType": "string"},
                        "start_chapter": {"bsonType": "int"},
                        "end_chapter": {"bsonType": ["int", "null"]},
                    },
                },
            },
        },
        "additionalProperties": True,
    }


def ensure_collection_with_validator(db: Database, name: str, json_schema: Dict[str, Any]) -> None:
    """Create or update a collection validator to the provided `$jsonSchema`.

    This function is idempotent and safe to call multiple times.
    """
    existing = db.list_collection_names()
    if name not in existing:
        db.create_collection(name, validator={"$jsonSchema": json_schema})
    else:
        # Update validator using collMod (Mongo 3.6+)
        db.command({
            "collMod": name,
            "validator": {"$jsonSchema": json_schema},
            # Keep existing validationAction/Level defaults
        })


def ensure_indexes(db: Database) -> None:
    """Ensure indexes for both collections.

    Mirrors the logic in repo/*.py and remains safe to call repeatedly.
    """
    chapters = db["chapters"]
    chapters.create_index(
        [("volume_id", ASCENDING), ("chapter_number", ASCENDING)],
        unique=True,
        name="volume_chapter_unique_idx",
    )

    states = db["world_states"]
    states.create_index(
        [("volume_id", DESCENDING), ("chapter_number", DESCENDING)],
        unique=True,
        name="volume_chapter_state_unique_idx",
    )


def ensure_collections(db: Database) -> None:
    """Ensure collections exist with validators and indexes applied."""
    ensure_collection_with_validator(db, "chapters", chapters_schema())
    ensure_collection_with_validator(db, "world_states", world_states_schema())
    ensure_indexes(db)

