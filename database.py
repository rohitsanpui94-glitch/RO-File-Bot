from pymongo import MongoClient, ASCENDING
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from bson import ObjectId

IST = ZoneInfo("Asia/Kolkata")


class Database:
    def __init__(self, uri, name):
        self.client = MongoClient(uri, serverSelectionTimeoutMS=10000)
        self.db = self.client[name]

    def connect(self):
        self.client.admin.command("ping")
        self.db.users.create_index("user_id", unique=True)
        self.db.files.create_index("code", unique=True)
        self.db.users.create_index("premium_until")
        self.db.downloads.create_index(
            [("user_id", ASCENDING), ("day", ASCENDING)]
        )
        self.db.messages.create_index("code", unique=True)

    def close(self):
        self.client.close()

    def touch_user(self, user):
        self.db.users.update_one(
            {"user_id": user.id},
            {
                "$set": {
                    "username": user.username,
                    "first_name": user.first_name,
                    "last_seen": datetime.now(timezone.utc),
                },
                "$setOnInsert": {
                    "created_at": datetime.now(timezone.utc)
                },
            },
            upsert=True,
        )

    def get_user(self, uid):
        return self.db.users.find_one({"user_id": uid}) or {}

    def is_premium(self, uid):
        """
        Return True only when the user has an active Premium subscription.

        PyMongo returns BSON dates as naive UTC datetimes by default.
        Convert a naive premium_until value to aware UTC before comparing
        it with datetime.now(timezone.utc), avoiding the naive/aware
        datetime TypeError that can interrupt file delivery.
        """
        user = self.get_user(uid)

        if not user.get("premium"):
            return False

        until = user.get("premium_until")

        # A Premium flag without an expiry is treated as non-expiring,
        # preserving the existing behaviour of this bot.
        if until is None:
            return True

        if not isinstance(until, datetime):
            return False

        if until.tzinfo is None:
            until = until.replace(tzinfo=timezone.utc)
        else:
            until = until.astimezone(timezone.utc)

        return until > datetime.now(timezone.utc)

    def grant_premium(self, uid, days=30):
        until = datetime.now(timezone.utc) + timedelta(days=days)
        self.db.users.update_one(
            {"user_id": uid},
            {
                "$set": {
                    "premium": True,
                    "premium_until": until,
                }
            },
            upsert=True,
        )
        return until

    def remove_premium(self, uid):
        self.db.users.update_one(
            {"user_id": uid},
            {
                "$set": {"premium": False},
                "$unset": {"premium_until": ""},
            },
        )

    def today_key(self):
        return datetime.now(IST).date().isoformat()

    def downloads_used(self, uid):
        doc = self.db.downloads.find_one(
            {"user_id": uid, "day": self.today_key()}
        ) or {}
        return int(doc.get("count", 0))

    def can_download(self, uid, limit):
        return self.is_premium(uid) or self.downloads_used(uid) < limit

    def count_download(self, uid):
        self.db.downloads.update_one(
            {"user_id": uid, "day": self.today_key()},
            {"$inc": {"count": 1}},
            upsert=True,
        )

    def add_file(self, doc):
        self.db.files.insert_one(doc)
        return doc["code"]

    def get_file(self, code):
        return self.db.files.find_one({"code": code})

    def all_files(self, limit=30):
        return list(self.db.files.find().sort("created_at", -1).limit(limit))

    def delete_file(self, code):
        return self.db.files.delete_one({"code": code}).deleted_count

    def add_message(self, doc):
        self.db.messages.insert_one(doc)

    def get_message(self, code):
        return self.db.messages.find_one({"code": code})

    def users_cursor(self):
        return self.db.users.find({}, {"user_id": 1})
