"""رکوردهای هر پروژه؛ شبیه‌ساز و ربات واقعی هر دو از همین استفاده می‌کنند."""
import time, uuid

LIMIT = 5000

class Data:
    def __init__(self, coll, owner, uid=""):
        self.coll, self.owner, self.uid = coll, owner, str(uid)

    def all(self, table=None):
        q = {"owner": self.owner, **({"table": table} if table else {})}
        return sorted(self.coll.find(q), key=lambda r: r["t"], reverse=True)

    def find(self, table, field, value, mine):
        return [r for r in self.all(table) if (not mine or r["uid"] == self.uid)
                and (not field or str(r["data"].get(field, "")) == value)]

    def add(self, table, data):
        if self.coll.count_documents({"owner": self.owner}) < LIMIT:
            self.coll.insert_one({"_id": uuid.uuid4().hex, "owner": self.owner, "uid": self.uid,
                                  "table": table, "data": data, "t": time.time()})

    def update(self, rec, changes):
        self.coll.update_one({"_id": rec["_id"]}, {"$set": {"data": {**rec["data"], **changes}}})

    def delete(self, rid):
        self.coll.delete_one({"_id": rid, "owner": self.owner})
