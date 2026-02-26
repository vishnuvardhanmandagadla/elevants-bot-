"""MongoDB connection manager using motor (async driver).

Collections:
  - users          : One doc per user (phone = unique key)
  - conversations  : One doc per chat session
  - bookings       : One doc per booking (also embedded in users.bookings[])
"""

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from config import settings

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None


def get_db() -> AsyncIOMotorDatabase:
    """Return the database instance. Call init_db() first during startup."""
    if _db is None:
        raise RuntimeError("Database not initialized — call init_db() first")
    return _db


async def init_db() -> None:
    """Connect to MongoDB and create indexes."""
    global _client, _db
    _client = AsyncIOMotorClient(settings.mongodb_uri)
    _db = _client[settings.mongodb_db_name]

    # Verify connection
    await _client.admin.command("ping")
    print(f"  [MongoDB] Connected to {settings.mongodb_uri}/{settings.mongodb_db_name}")

    # Create indexes
    await _db.users.create_index("phone", unique=True)
    await _db.conversations.create_index([("phone", 1), ("is_active", 1)])
    await _db.conversations.create_index("session_id")
    await _db.bookings.create_index("phone")
    await _db.bookings.create_index("order_id")
    print("  [MongoDB] Indexes created")


async def close_db() -> None:
    """Close the MongoDB connection."""
    global _client, _db
    if _client:
        _client.close()
        _client = None
        _db = None
        print("  [MongoDB] Connection closed")
