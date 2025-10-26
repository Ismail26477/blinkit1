from mongo_client import db

# List collections to test connection
print("Collections:", db.list_collection_names())
