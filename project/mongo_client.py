import os
from pymongo import MongoClient
from dotenv import load_dotenv

# Load .env first
load_dotenv()  # Make sure this runs BEFORE you access MONGO_URI

MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise ValueError("MONGO_URI not set in .env")

# Connect to MongoDB
client = MongoClient(MONGO_URI)

# Select your database (replace 'vedaai' with your DB name if different)
db = client.get_database("vedaai")
