import boto3
from datetime import datetime, timezone
from decimal import Decimal
from functools import wraps
import json
import logging
import os
import secrets
import uuid


from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
# ---------------- AWS CONNECTION ----------------
REGION = os.environ.get("AWS_REGION", "ap-south-1")

dynamodb = boto3.resource('dynamodb', region_name=REGION)
sns = boto3.client('sns', region_name=REGION)

users_table = dynamodb.Table('SriAnandha_Users')
data_table = dynamodb.Table('SriAnandha_Jewelry')
data_table = dynamodb.Table('SriAnandha_Wishlist')
data_table = dynamodb.Table('SriAnandha_Cart')
data_table = dynamodb.Table('SriAnandha_Orders')
SNS_TOPIC_ARN = "arn:aws:sns:ap-southeast-2:698861908996:SriAnandhaJewelers:de62c645-7daf-4e6f-b8a6-55a414ce7a67"
# ---------------------------------------------------------------------------
# Application Configuration
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("sri_anandha_jewelers")

# AWS Configuration (credentials come automatically from EC2 IAM Role)
AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")
SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "").strip()

# Storage mode: "dynamodb" (default for AWS EC2) or "local" (offline preview)
STORAGE_MODE = os.environ.get("STORAGE_MODE", "dynamodb").strip().lower()
LOCAL_DB_FILE = os.environ.get(
    "LOCAL_DB_FILE",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "local_data.json"),
)

# DynamoDB Table Names (override via environment variables if needed)
USERS_TABLE_NAME = os.environ.get("USERS_TABLE", "SriAnandha_Users")
JEWELRY_TABLE_NAME = os.environ.get("JEWELRY_TABLE", "SriAnandha_Jewelry")
WISHLIST_TABLE_NAME = os.environ.get("WISHLIST_TABLE", "SriAnandha_Wishlist")
CART_TABLE_NAME = os.environ.get("CART_TABLE", "SriAnandha_Cart")
ORDERS_TABLE_NAME = os.environ.get("ORDERS_TABLE", "SriAnandha_Orders")

GST_RATE = Decimal("0.03")  # 3% GST standard for gold jewelry in India
QUIZ_PASS_THRESHOLD = 5     # Minimum 5 out of 8 correct answers to earn 10% coupon
QUIZ_DISCOUNT_PERCENT = 10


# ---------------------------------------------------------------------------
# Curated South Indian Wedding Jewelry Exhibition Catalog
# ---------------------------------------------------------------------------
INITIAL_JEWELRY_CATALOG = [
    {
        "jewelry_id": "SAJ-001",
        "name": "Mahalakshmi Kemp Temple Haram",
        "category": "Temple Necklaces",
        "price": Decimal("185000"),
        "weight_grams": "68.5 g",
        "purity": "22K BIS Hallmarked Gold",
        "stones": "Uncut Kemp Rubies & South Sea Pearls",
        "region_origin": "Nagercoil, Tamil Nadu",
        "artwork_key": "haram",
        "featured": True,
        "in_stock": True,
        "description": (
            "A grand bridal long necklace featuring Goddess Lakshmi seated on a lotus "
            "pendant, framed by hand-cut red Kemp stones and delicate pearl tassels."
        ),
        "heritage_story": (
            "Handcrafted using the centuries-old Nagercoil temple setting technique, "
            "each Kemp cabochon is individually encased in 22K gold sheet without glue."
        ),
    },
    {
        "jewelry_id": "SAJ-002",
        "name": "Raja Kasu Mala (108 Sovereign Coin Necklace)",
        "category": "Kasu & Mango Mala",
        "price": Decimal("240000"),
        "weight_grams": "88.0 g",
        "purity": "22K BIS Hallmarked Gold",
        "stones": "Antique Matte Finish Lakshmi Coins",
        "region_origin": "Coimbatore, Tamil Nadu",
        "artwork_key": "kasu",
        "featured": True,
        "in_stock": True,
        "description": (
            "Overlapping 22K gold coins embossed with Ashtalakshmi motifs, symbolizing "
            "abundant prosperity for the South Indian Muhurtham ceremony."
        ),
        "heritage_story": (
            "Traditionally gifted as an heirloom across generations, the rhythmic overlap "
            "of coins drapes gracefully over Kanjeevaram bridal silk."
        ),
    },
    {
        "jewelry_id": "SAJ-003",
        "name": "Pachai Manga Mala (Emerald Mango Necklace)",
        "category": "Kasu & Mango Mala",
        "price": Decimal("165000"),
        "weight_grams": "60.2 g",
        "purity": "22K BIS Hallmarked Gold",
        "stones": "Cabochon Rubies & Panna Emeralds",
        "region_origin": "Chettinad, Tamil Nadu",
        "artwork_key": "manga",
        "featured": True,
        "in_stock": True,
        "description": (
            "Sacred mango-shaped gold paisley units alternate with lush green emerald "
            "accents and ruby center-stones in classic Chettinad bridal artistry."
        ),
        "heritage_story": (
            "Inspired by sacred mango leaves hung at wedding mandapams, the Manga Mala "
            "celebrates fertility, renewal, and auspicious beginnings."
        ),
    },
    {
        "jewelry_id": "SAJ-004",
        "name": "Mayilattam Nakshi Temple Jhumkas",
        "category": "Earrings & Jhumkas",
        "price": Decimal("58000"),
        "weight_grams": "21.4 g",
        "purity": "22K BIS Hallmarked Gold",
        "stones": "Kemp Rubies & Basra-style Pearl Drops",
        "region_origin": "Madurai, Tamil Nadu",
        "artwork_key": "jhumka",
        "featured": True,
        "in_stock": True,
        "description": (
            "Bell-shaped bridal jhumkas crowned with dancing peacock (Mayil) studs and "
            "tiered pearl fringes that chime softly with movement."
        ),
        "heritage_story": (
            "Sculpted using traditional Nakshi repoussé embossing by third-generation "
            "goldsmiths in the temple city of Madurai."
        ),
    },
    {
        "jewelry_id": "SAJ-005",
        "name": "Bridal Mattal & Jhumka Ensemble",
        "category": "Earrings & Jhumkas",
        "price": Decimal("74500"),
        "weight_grams": "27.8 g",
        "purity": "22K BIS Hallmarked Gold",
        "stones": "Freshwater Pearls & Ruby Floral Studs",
        "region_origin": "Mylapore, Chennai",
        "artwork_key": "mattal",
        "featured": False,
        "in_stock": True,
        "description": (
            "Complete ear-ornament set pairing classic temple jhumkas with three-strand "
            "pearl Mattal ear chains that hook gracefully into the bridal braid."
        ),
        "heritage_story": (
            "Designed to balance the weight of heirloom bridal jhumkas while framing the "
            "bride's profile in shimmering rows of ivory pearls."
        ),
    },
    {
        "jewelry_id": "SAJ-006",
        "name": "Ashtalakshmi Oddiyanam (Bridal Waist Belt)",
        "category": "Waist Belts & Armlets",
        "price": Decimal("310000"),
        "weight_grams": "114.0 g",
        "purity": "22K BIS Hallmarked Gold",
        "stones": "Kemp Rubies, Emeralds & Gold Ghungroos",
        "region_origin": "Thanjavur, Tamil Nadu",
        "artwork_key": "oddiyanam",
        "featured": True,
        "in_stock": True,
        "description": (
            "Regal articulated gold waist belt depicting the eight manifestations of "
            "Goddess Lakshmi, edged with miniature gold bells."
        ),
        "heritage_story": (
            "A signature centerpiece of Thanjavur bridal attire, engineered with hinged "
            "links to contour smoothly around pleated silk sarees."
        ),
    },
    {
        "jewelry_id": "SAJ-007",
        "name": "Nagas Vanki (Traditional Bridal Armlet)",
        "category": "Waist Belts & Armlets",
        "price": Decimal("92000"),
        "weight_grams": "34.0 g",
        "purity": "22K BIS Hallmarked Gold",
        "stones": "Deep Kemp Rubies & Uncut Spinel",
        "region_origin": "Kumbakonam, Tamil Nadu",
        "artwork_key": "vanki",
        "featured": False,
        "in_stock": True,
        "description": (
            "Iconic inverted-V upper armlet adorned with coiled serpent guardians and a "
            "peacock crest, finished with an adjustable silk-braid tie."
        ),
        "heritage_story": (
            "Worn on the upper arm since Chola-era royal courts, the Vanki symbolizes "
            "protection, poise, and classical Bharatanatyam grace."
        ),
    },
    {
        "jewelry_id": "SAJ-008",
        "name": "Surya-Chandra Nethichutti (Maang Tikka)",
        "category": "Bridal Sets",
        "price": Decimal("46000"),
        "weight_grams": "16.5 g",
        "purity": "22K BIS Hallmarked Gold",
        "stones": "Kemp Rubies & Seed Pearls",
        "region_origin": "Tiruchirappalli, Tamil Nadu",
        "artwork_key": "nethichutti",
        "featured": False,
        "in_stock": True,
        "description": (
            "Traditional forehead ornament featuring a lotus centerpiece flanked by "
            "celestial Sun (Surya) and Moon (Chandra) plaques."
        ),
        "heritage_story": (
            "Aligning with the Ajna chakra on the bride's forehead, this ensemble honors "
            "cosmic harmony and wisdom on the wedding morning."
        ),
    },
    {
        "jewelry_id": "SAJ-009",
        "name": "Kemp & Gold Temple Kangan Pair",
        "category": "Bridal Sets",
        "price": Decimal("128000"),
        "weight_grams": "48.0 g",
        "purity": "22K BIS Hallmarked Gold",
        "stones": "Square-Cut Kemp Rubies & Green Agate",
        "region_origin": "Salem, Tamil Nadu",
        "artwork_key": "bangles",
        "featured": False,
        "in_stock": True,
        "description": (
            "Matched pair of heavy screw-clasp bridal bangles sculpted with alternating "
            "floral medallions and antique granulation work."
        ),
        "heritage_story": (
            "Built with concealed traditional screw pins for a seamless circular silhouette "
            "and secure heirloom wear."
        ),
    },
    {
        "jewelry_id": "SAJ-010",
        "name": "Poothali & Mullai Mottu Bridal Collar",
        "category": "Temple Necklaces",
        "price": Decimal("142000"),
        "weight_grams": "52.0 g",
        "purity": "22K BIS Hallmarked Gold",
        "stones": "22K Sculpted Gold Jasmine Buds & Rubies",
        "region_origin": "Palakkad Heritage Craft",
        "artwork_key": "mullai",
        "featured": True,
        "in_stock": True,
        "description": (
            "Luminous short bridal necklace composed of interlocking golden jasmine buds "
            "(Mullai Mottu) that catch candlelight with every turn."
        ),
        "heritage_story": (
            "Inspired by fresh jasmine garlands offered in South Indian temples, layered "
            "traditionally above longer Kasu and Lakshmi Harams."
        ),
    },
]

# ---------------------------------------------------------------------------
# South Indian Traditional Jewelry Quiz Questions
# ---------------------------------------------------------------------------
QUIZ_QUESTIONS = [
    {
        "id": "q1",
        "question": "What are the deep crimson cabochon stones traditionally set in Nagercoil temple jewelry known as?",
        "options": [
            "Kemp stones",
            "Polki diamonds",
            "Blue sapphires",
            "Turquoise beads",
        ],
        "answer": "Kemp stones",
        "explanation": "Kemp stones are deep red foil-backed cabochon stones iconic to Nagercoil and South Indian temple jewelry.",
    },
    {
        "id": "q2",
        "question": "Which South Indian bridal necklace is crafted from overlapping gold coins embossed with Goddess Lakshmi?",
        "options": [
            "Rani Haar",
            "Kasu Mala",
            "Mangalsutra",
            "Choker Patti",
        ],
        "answer": "Kasu Mala",
        "explanation": "'Kasu' means coin in Tamil and Malayalam; the Kasu Mala symbolizes wealth and auspiciousness.",
    },
    {
        "id": "q3",
        "question": "What is the ornate gold waist belt worn over a South Indian bride's Kanjeevaram silk saree called?",
        "options": [
            "Nethichutti",
            "Oddiyanam",
            "Jhumka",
            "Kangan",
        ],
        "answer": "Oddiyanam",
        "explanation": "The Oddiyanam (or Vaddanam) accentuates the bridal saree drape and often depicts Ashtalakshmi motifs.",
    },
    {
        "id": "q4",
        "question": "The traditional 'Manga Mala' necklace takes its paisley shape from which auspicious motif?",
        "options": [
            "Lotus petal",
            "Mango (Manga)",
            "Banyan leaf",
            "Conch shell",
        ],
        "answer": "Mango (Manga)",
        "explanation": "'Manga' means mango—an auspicious motif tied to abundance and wedding mandapam decor.",
    },
    {
        "id": "q5",
        "question": "Which upper-arm ornament has a signature inverted-V shape worn by classical dancers and brides?",
        "options": [
            "Vanki",
            "Mattal",
            "Haaram",
            "Jimikki",
        ],
        "answer": "Vanki",
        "explanation": "The Vanki (traditional armlet) features an inverted-V arch often crowned with Nagas or peacock carvings.",
    },
    {
        "id": "q6",
        "question": "What is the three-dimensional hand-embossed gold relief artistry used on temple jewelry called?",
        "options": [
            "Meenakari",
            "Nakshi work",
            "Filigree",
            "Jadau",
        ],
        "answer": "Nakshi work",
        "explanation": "Nakshi involves intricate hand-chasing and repoussé embossing to create deity and floral sculptures in 22K gold.",
    },
    {
        "id": "q7",
        "question": "Which bridal head ornament runs along the center parting and is flanked by Sun and Moon hair plaques?",
        "options": [
            "Nethichutti",
            "Oddiyanam",
            "Poothali",
            "Kasu Mala",
        ],
        "answer": "Nethichutti",
        "explanation": "Nethichutti (Netri Chutti) adorns the forehead and is paired with Surya (Sun) and Chandra (Moon) clips.",
    },
    {
        "id": "q8",
        "question": "What are the pearl or gold ear-chains that connect bridal jhumkas up into the hair?",
        "options": [
            "Mullai Mottu",
            "Mattal",
            "Kangan",
            "Haram",
        ],
        "answer": "Mattal",
        "explanation": "Mattal (or Champaswaralu) support the weight of heavy bridal jhumkas while framing the face.",
    },
]


# ---------------------------------------------------------------------------
# AWS Boto3 Clients & Storage Helpers
# ---------------------------------------------------------------------------
_dynamodb_resource = None
_sns_client = None


def get_dynamodb_resource():
    """Return a cached boto3 DynamoDB resource using the EC2 IAM Role."""
    global _dynamodb_resource
    if _dynamodb_resource is None:
        _dynamodb_resource = boto3.resource("dynamodb", region_name=AWS_REGION)
    return _dynamodb_resource


def get_sns_client():
    """Return a cached boto3 SNS client using the EC2 IAM Role."""
    global _sns_client
    if _sns_client is None:
        _sns_client = boto3.client("sns", region_name=AWS_REGION)
    return _sns_client


def _load_local_db():
    """Read local JSON fallback data when STORAGE_MODE='local'."""
    if not os.path.exists(LOCAL_DB_FILE):
        return {
            "users": {},
            "jewelry": {},
            "wishlist": {},
            "cart": {},
            "orders": {},
        }
    with open(LOCAL_DB_FILE, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _save_local_db(data):
    """Persist local JSON fallback data cleanly."""
    with open(LOCAL_DB_FILE, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, default=str)


def to_python_numbers(obj):
    """Recursively convert DynamoDB Decimal values to int/float for JSON/templates."""
    if isinstance(obj, list):
        return [to_python_numbers(item) for item in obj]
    if isinstance(obj, dict):
        return {k: to_python_numbers(v) for k, v in obj.items()}
    if isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    return obj


def utc_now_iso():
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


# ---------------------------------------------------------------------------
# Amazon SNS Notification Integration
# ---------------------------------------------------------------------------
def send_sns_notification(subject, message):
    """
    Publish an event notification to Amazon SNS via Boto3.
    Fails gracefully if SNS_TOPIC_ARN is not configured or offline.
    """
    if not SNS_TOPIC_ARN:
        logger.info("SNS skipped (SNS_TOPIC_ARN not set): %s", subject)
        return False
    try:
        client = get_sns_client()
        response = client.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=subject[:100],
            Message=message,
        )
        logger.info("SNS published (%s): MessageId=%s", subject, response.get("MessageId"))
        return True
    except (ClientError, BotoCoreError, NoCredentialsError) as exc:
        logger.warning("SNS publish failed for '%s': %s", subject, exc)
        return False


# ---------------------------------------------------------------------------
# DynamoDB Data Access Layer (with optional STORAGE_MODE='local')
# ---------------------------------------------------------------------------
_catalog_seeded = False


def ensure_jewelry_seeded():
    """Seed the curated South Indian wedding jewelry catalog if empty."""
    global _catalog_seeded
    if _catalog_seeded:
        return

    if STORAGE_MODE == "local":
        db = _load_local_db()
        if not db["jewelry"]:
            for item in INITIAL_JEWELRY_CATALOG:
                db["jewelry"][item["jewelry_id"]] = to_python_numbers(item)
            _save_local_db(db)
        _catalog_seeded = True
        return

    try:
        table = get_dynamodb_resource().Table(JEWELRY_TABLE_NAME)
        scan_resp = table.scan(Limit=1)
        if not scan_resp.get("Items"):
            with table.batch_writer() as batch:
                for item in INITIAL_JEWELRY_CATALOG:
                    batch.put_item(Item=item)
            logger.info("Seeded %d pieces into %s", len(INITIAL_JEWELRY_CATALOG), JEWELRY_TABLE_NAME)
        _catalog_seeded = True
    except (ClientError, BotoCoreError, NoCredentialsError) as exc:
        logger.warning("Could not seed DynamoDB jewelry table: %s", exc)


def db_list_jewelry():
    """Fetch all jewelry items from DynamoDB (or local store)."""
    ensure_jewelry_seeded()
    if STORAGE_MODE == "local":
        db = _load_local_db()
        items = list(db["jewelry"].values())
        items.sort(key=lambda x: x["jewelry_id"])
        return items

    try:
        table = get_dynamodb_resource().Table(JEWELRY_TABLE_NAME)
        items = []
        resp = table.scan()
        items.extend(resp.get("Items", []))
        while "LastEvaluatedKey" in resp:
            resp = table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
            items.extend(resp.get("Items", []))
        converted = [to_python_numbers(item) for item in items]
        converted.sort(key=lambda x: x["jewelry_id"])
        return converted
    except (ClientError, BotoCoreError, NoCredentialsError) as exc:
        logger.error("DynamoDB scan failed on %s: %s", JEWELRY_TABLE_NAME, exc)
        flash(
            "Unable to reach Amazon DynamoDB. Verify IAM Role permissions, AWS_REGION, "
            "and that all SriAnandha_* tables exist.",
            "warning",
        )
        return [to_python_numbers(item) for item in INITIAL_JEWELRY_CATALOG]


def db_get_jewelry(jewelry_id):
    """Fetch a single jewelry item by its partition key `jewelry_id`."""
    ensure_jewelry_seeded()
    if STORAGE_MODE == "local":
        db = _load_local_db()
        return db["jewelry"].get(jewelry_id)

    try:
        table = get_dynamodb_resource().Table(JEWELRY_TABLE_NAME)
        resp = table.get_item(Key={"jewelry_id": jewelry_id})
        item = resp.get("Item")
        return to_python_numbers(item) if item else None
    except (ClientError, BotoCoreError, NoCredentialsError) as exc:
        logger.error("DynamoDB get_item failed on %s: %s", JEWELRY_TABLE_NAME, exc)
        return None


def db_get_user(email):
    """Fetch a user profile by partition key `email`."""
    email = email.strip().lower()
    if STORAGE_MODE == "local":
        db = _load_local_db()
        return db["users"].get(email)

    table = get_dynamodb_resource().Table(USERS_TABLE_NAME)
    resp = table.get_item(Key={"email": email})
    item = resp.get("Item")
    return to_python_numbers(item) if item else None


def db_create_user(user_item):
    """Create a new user in SriAnandha_Users."""
    email = user_item["email"].strip().lower()
    user_item["email"] = email

    if STORAGE_MODE == "local":
        db = _load_local_db()
        if email in db["users"]:
            return False
        db["users"][email] = to_python_numbers(user_item)
        _save_local_db(db)
        return True

    table = get_dynamodb_resource().Table(USERS_TABLE_NAME)
    try:
        table.put_item(
            Item=user_item,
            ConditionExpression="attribute_not_exists(email)",
        )
        return True
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


def db_update_user_quiz(email, score, passed, coupon_code):
    """Save quiz result and 10% discount coupon under the user's profile."""
    email = email.strip().lower()
    earned_at = utc_now_iso()

    if STORAGE_MODE == "local":
        db = _load_local_db()
        user = db["users"].get(email)
        if not user:
            return
        user["quiz_score"] = score
        user["quiz_passed"] = passed
        if passed and not user.get("coupon_code"):
            user["coupon_code"] = coupon_code
            user["coupon_discount_percent"] = QUIZ_DISCOUNT_PERCENT
            user["coupon_used"] = False
            user["coupon_earned_at"] = earned_at
        _save_local_db(db)
        return

    table = get_dynamodb_resource().Table(USERS_TABLE_NAME)
    if passed:
        table.update_item(
            Key={"email": email},
            UpdateExpression=(
                "SET quiz_score = :score, quiz_passed = :passed, "
                "coupon_code = if_not_exists(coupon_code, :code), "
                "coupon_discount_percent = :disc, "
                "coupon_used = if_not_exists(coupon_used, :used), "
                "coupon_earned_at = if_not_exists(coupon_earned_at, :earned)"
            ),
            ExpressionAttributeValues={
                ":score": score,
                ":passed": True,
                ":code": coupon_code,
                ":disc": QUIZ_DISCOUNT_PERCENT,
                ":used": False,
                ":earned": earned_at,
            },
        )
    else:
        table.update_item(
            Key={"email": email},
            UpdateExpression="SET quiz_score = :score, quiz_passed = if_not_exists(quiz_passed, :passed)",
            ExpressionAttributeValues={
                ":score": score,
                ":passed": False,
            },
        )


def db_mark_coupon_used(email):
    """Mark the user's 10% quiz coupon as redeemed after checkout."""
    email = email.strip().lower()
    if STORAGE_MODE == "local":
        db = _load_local_db()
        if email in db["users"]:
            db["users"][email]["coupon_used"] = True
            _save_local_db(db)
        return

    table = get_dynamodb_resource().Table(USERS_TABLE_NAME)
    table.update_item(
        Key={"email": email},
        UpdateExpression="SET coupon_used = :used",
        ExpressionAttributeValues={":used": True},
    )


def db_get_wishlist(email):
    """Return enriched wishlist items for the given user."""
    email = email.strip().lower()
    if STORAGE_MODE == "local":
        db = _load_local_db()
        entries = list(db["wishlist"].get(email, {}).values())
    else:
        table = get_dynamodb_resource().Table(WISHLIST_TABLE_NAME)
        resp = table.query(KeyConditionExpression=Key("user_email").eq(email))
        entries = [to_python_numbers(i) for i in resp.get("Items", [])]

    catalog_map = {item["jewelry_id"]: item for item in db_list_jewelry()}
    enriched = []
    for entry in entries:
        product = catalog_map.get(entry["jewelry_id"])
        if product:
            enriched.append({**product, "added_at": entry.get("added_at", "")})
    return enriched


def db_add_wishlist(email, jewelry_id):
    """Save a jewelry piece to the user's wishlist."""
    email = email.strip().lower()
    item = {
        "user_email": email,
        "jewelry_id": jewelry_id,
        "added_at": utc_now_iso(),
    }
    if STORAGE_MODE == "local":
        db = _load_local_db()
        db["wishlist"].setdefault(email, {})[jewelry_id] = item
        _save_local_db(db)
        return

    table = get_dynamodb_resource().Table(WISHLIST_TABLE_NAME)
    table.put_item(Item=item)


def db_remove_wishlist(email, jewelry_id):
    """Remove a jewelry piece from the user's wishlist."""
    email = email.strip().lower()
    if STORAGE_MODE == "local":
        db = _load_local_db()
        db["wishlist"].get(email, {}).pop(jewelry_id, None)
        _save_local_db(db)
        return

    table = get_dynamodb_resource().Table(WISHLIST_TABLE_NAME)
    table.delete_item(Key={"user_email": email, "jewelry_id": jewelry_id})


def db_get_cart(email):
    """Return enriched shopping cart items for the given user."""
    email = email.strip().lower()
    if STORAGE_MODE == "local":
        db = _load_local_db()
        entries = list(db["cart"].get(email, {}).values())
    else:
        table = get_dynamodb_resource().Table(CART_TABLE_NAME)
        resp = table.query(KeyConditionExpression=Key("user_email").eq(email))
        entries = [to_python_numbers(i) for i in resp.get("Items", [])]

    catalog_map = {item["jewelry_id"]: item for item in db_list_jewelry()}
    enriched = []
    for entry in entries:
        product = catalog_map.get(entry["jewelry_id"])
        if product:
            qty = max(1, int(entry.get("quantity", 1)))
            line_total = int(product["price"]) * qty
            enriched.append(
                {
                    **product,
                    "quantity": qty,
                    "line_total": line_total,
                    "added_at": entry.get("added_at", ""),
                }
            )
    return enriched


def db_set_cart_item(email, jewelry_id, quantity):
    """Insert or update a cart item's quantity (removes if quantity <= 0)."""
    email = email.strip().lower()
    if quantity <= 0:
        db_remove_cart_item(email, jewelry_id)
        return

    quantity = min(int(quantity), 20)
    item = {
        "user_email": email,
        "jewelry_id": jewelry_id,
        "quantity": quantity,
        "added_at": utc_now_iso(),
    }
    if STORAGE_MODE == "local":
        db = _load_local_db()
        db["cart"].setdefault(email, {})[jewelry_id] = item
        _save_local_db(db)
        return

    table = get_dynamodb_resource().Table(CART_TABLE_NAME)
    table.put_item(Item=item)


def db_add_to_cart(email, jewelry_id, delta=1):
    """Increment quantity of an item in the user's cart."""
    current_items = db_get_cart(email)
    existing_qty = 0
    for item in current_items:
        if item["jewelry_id"] == jewelry_id:
            existing_qty = item["quantity"]
            break
    db_set_cart_item(email, jewelry_id, existing_qty + delta)


def db_remove_cart_item(email, jewelry_id):
    """Remove an item from the user's cart."""
    email = email.strip().lower()
    if STORAGE_MODE == "local":
        db = _load_local_db()
        db["cart"].get(email, {}).pop(jewelry_id, None)
        _save_local_db(db)
        return

    table = get_dynamodb_resource().Table(CART_TABLE_NAME)
    table.delete_item(Key={"user_email": email, "jewelry_id": jewelry_id})


def db_clear_cart(email):
    """Delete all items from the user's shopping cart after checkout."""
    email = email.strip().lower()
    if STORAGE_MODE == "local":
        db = _load_local_db()
        db["cart"][email] = {}
        _save_local_db(db)
        return

    table = get_dynamodb_resource().Table(CART_TABLE_NAME)
    resp = table.query(KeyConditionExpression=Key("user_email").eq(email))
    with table.batch_writer() as batch:
        for item in resp.get("Items", []):
            batch.delete_item(
                Key={"user_email": email, "jewelry_id": item["jewelry_id"]}
            )


def db_create_order(order_item):
    """Persist a completed bridal jewelry order in SriAnandha_Orders."""
    if STORAGE_MODE == "local":
        db = _load_local_db()
        email = order_item["user_email"]
        db["orders"].setdefault(email, []).append(to_python_numbers(order_item))
        _save_local_db(db)
        return

    table = get_dynamodb_resource().Table(ORDERS_TABLE_NAME)
    table.put_item(Item=order_item)


def db_get_orders(email):
    """Fetch all past orders for a user, newest first."""
    email = email.strip().lower()
    if STORAGE_MODE == "local":
        db = _load_local_db()
        orders = list(db["orders"].get(email, []))
    else:
        table = get_dynamodb_resource().Table(ORDERS_TABLE_NAME)
        resp = table.query(KeyConditionExpression=Key("user_email").eq(email))
        orders = [to_python_numbers(i) for i in resp.get("Items", [])]

    orders.sort(key=lambda o: o.get("created_at", ""), reverse=True)
    return orders


# ---------------------------------------------------------------------------
# Template Helpers, Formatting & Security (CSRF + Auth)
# ---------------------------------------------------------------------------
def format_inr(value):
    """Format an integer/Decimal amount in Indian Rupee grouping (e.g. ₹1,85,000)."""
    try:
        amount = int(round(float(value)))
    except (TypeError, ValueError):
        return "₹0"
    sign = "-" if amount < 0 else ""
    s = str(abs(amount))
    if len(s) <= 3:
        return f"{sign}₹{s}"
    last3 = s[-3:]
    rest = s[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    formatted_rest = ",".join(reversed(groups))
    return f"{sign}₹{formatted_rest},{last3}"


app.jinja_env.filters["inr"] = format_inr


def get_csrf_token():
    """Generate or retrieve the session CSRF token."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def validate_csrf():
    """Validate CSRF token on state-changing POST requests."""
    token = request.form.get("csrf_token", "")
    session_token = session.get("csrf_token", "")
    if not token or not session_token or not secrets.compare_digest(token, session_token):
        abort(403, description="Invalid or missing CSRF token. Please refresh and try again.")


def login_required(view_func):
    """Decorator to protect routes that require an authenticated customer."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_email" not in session:
            flash("Please sign in to access this feature.", "info")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)
    return wrapped


@app.context_processor
def inject_global_template_vars():
    """Make user info, nav counts, and CSRF helper available to every template."""
    user_email = session.get("user_email")
    wishlist_count = 0
    cart_count = 0
    if user_email:
        try:
            wishlist_count = len(db_get_wishlist(user_email))
            cart_count = sum(item["quantity"] for item in db_get_cart(user_email))
        except Exception as exc:
            logger.debug("Nav count lookup skipped: %s", exc)

    return {
        "csrf_token": get_csrf_token,
        "current_user_email": user_email,
        "current_user_name": session.get("user_name"),
        "wishlist_count": wishlist_count,
        "cart_count": cart_count,
        "storage_mode": STORAGE_MODE,
        "aws_region": AWS_REGION,
    }


# ---------------------------------------------------------------------------
# Web Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    """Home page showcasing the Virtual Bridal Exhibition and featured collections."""
    all_items = db_list_jewelry()
    featured_items = [item for item in all_items if item.get("featured")][:6]
    categories = sorted({item["category"] for item in all_items})
    return render_template(
        "index.html",
        featured_items=featured_items,
        categories=categories,
        total_pieces=len(all_items),
    )


@app.route("/collection")
def collection():
    """Virtual Exhibition & Store with category and keyword filtering."""
    selected_category = request.args.get("category", "All").strip()
    search_query = request.args.get("q", "").strip().lower()

    all_items = db_list_jewelry()
    categories = ["All"] + sorted({item["category"] for item in all_items})

    filtered = all_items
    if selected_category and selected_category != "All":
        filtered = [i for i in filtered if i["category"] == selected_category]
    if search_query:
        filtered = [
            i
            for i in filtered
            if search_query in i["name"].lower()
            or search_query in i["description"].lower()
            or search_query in i["stones"].lower()
            or search_query in i["region_origin"].lower()
        ]

    wishlist_ids = set()
    if "user_email" in session:
        try:
            wishlist_ids = {w["jewelry_id"] for w in db_get_wishlist(session["user_email"])}
        except Exception:
            wishlist_ids = set()

    return render_template(
        "collection.html",
        items=filtered,
        categories=categories,
        selected_category=selected_category,
        search_query=request.args.get("q", ""),
        wishlist_ids=wishlist_ids,
    )


@app.route("/jewelry/<jewelry_id>")
def product_detail(jewelry_id):
    """Individual Exhibition Piece page with heritage details."""
    item = db_get_jewelry(jewelry_id)
    if not item:
        flash("Requested jewelry piece was not found.", "warning")
        return redirect(url_for("collection"))

    all_items = db_list_jewelry()
    related = [
        p for p in all_items if p["category"] == item["category"] and p["jewelry_id"] != jewelry_id
    ][:3]

    in_wishlist = False
    if "user_email" in session:
        try:
            in_wishlist = any(
                w["jewelry_id"] == jewelry_id for w in db_get_wishlist(session["user_email"])
            )
        except Exception:
            in_wishlist = False

    return render_template(
        "product_detail.html",
        item=item,
        related=related,
        in_wishlist=in_wishlist,
    )


# ---------------------------------------------------------------------------
# Authentication Routes (Register / Login / Logout)
# ---------------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    """Customer registration backed by Amazon DynamoDB (SriAnandha_Users)."""
    if "user_email" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        validate_csrf()
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not email or not password:
            flash("Full name, email address, and password are required.", "danger")
            return render_template("register.html")
        if "@" not in email or "." not in email:
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html")
        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html")
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        user_record = {
            "email": email,
            "user_id": f"USR-{uuid.uuid4().hex[:8].upper()}",
            "full_name": full_name,
            "phone": phone,
            "password_hash": generate_password_hash(password),
            "quiz_passed": False,
            "quiz_score": 0,
            "created_at": utc_now_iso(),
        }

        try:
            created = db_create_user(user_record)
        except (ClientError, BotoCoreError, NoCredentialsError) as exc:
            logger.error("Registration DynamoDB error: %s", exc)
            flash("Database error during registration. Check AWS DynamoDB configuration.", "danger")
            return render_template("register.html")

        if not created:
            flash("An account with this email already exists. Please log in.", "warning")
            return redirect(url_for("login"))

        send_sns_notification(
            subject="New Customer Registration - Sri Anandha Jewelers",
            message=(
                f"Namaskaram! A new customer registered at Sri Anandha Jewelers.\n"
                f"Name: {full_name}\n"
                f"Email: {email}\n"
                f"Phone: {phone or 'Not provided'}\n"
                f"Time: {user_record['created_at']}"
            ),
        )

        session["user_email"] = email
        session["user_name"] = full_name
        flash(
            f"Vanakkam {full_name}! Your account is ready. Take our Heritage Quiz to unlock 10% off!",
            "success",
        )
        return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Customer sign-in verified against SriAnandha_Users."""
    if "user_email" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        validate_csrf()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        try:
            user = db_get_user(email)
        except (ClientError, BotoCoreError, NoCredentialsError) as exc:
            logger.error("Login DynamoDB error: %s", exc)
            flash("Unable to connect to Amazon DynamoDB. Verify IAM Role & table setup.", "danger")
            return render_template("login.html")

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        session["user_email"] = user["email"]
        session["user_name"] = user["full_name"]
        flash(f"Welcome back, {user['full_name']}!", "success")

        next_url = request.args.get("next") or request.form.get("next")
        if next_url and next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    """Sign out the current customer."""
    validate_csrf()
    session.pop("user_email", None)
    session.pop("user_name", None)
    flash("You have been signed out safely.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Wishlist Routes
# ---------------------------------------------------------------------------
@app.route("/wishlist")
@login_required
def wishlist():
    """Display the user's saved bridal jewelry wishlist."""
    items = db_get_wishlist(session["user_email"])
    return render_template("wishlist.html", items=items)


@app.route("/wishlist/add/<jewelry_id>", methods=["POST"])
@login_required
def add_to_wishlist(jewelry_id):
    """Save a jewelry piece to the user's wishlist."""
    validate_csrf()
    item = db_get_jewelry(jewelry_id)
    if not item:
        flash("Jewelry item not found.", "warning")
        return redirect(url_for("collection"))

    db_add_wishlist(session["user_email"], jewelry_id)
    flash(f"Saved '{item['name']}' to your Wishlist.", "success")
    return redirect(request.referrer or url_for("collection"))


@app.route("/wishlist/remove/<jewelry_id>", methods=["POST"])
@login_required
def remove_from_wishlist(jewelry_id):
    """Remove an item from the user's wishlist."""
    validate_csrf()
    db_remove_wishlist(session["user_email"], jewelry_id)
    flash("Removed item from your Wishlist.", "info")
    return redirect(request.referrer or url_for("wishlist"))


@app.route("/wishlist/move-to-cart/<jewelry_id>", methods=["POST"])
@login_required
def move_to_cart(jewelry_id):
    """Move an item from Wishlist directly into the Shopping Cart."""
    validate_csrf()
    item = db_get_jewelry(jewelry_id)
    if not item:
        flash("Jewelry item not found.", "warning")
        return redirect(url_for("wishlist"))

    db_add_to_cart(session["user_email"], jewelry_id, delta=1)
    db_remove_wishlist(session["user_email"], jewelry_id)
    flash(f"Moved '{item['name']}' from Wishlist to Shopping Cart.", "success")
    return redirect(url_for("cart"))


# ---------------------------------------------------------------------------
# Shopping Cart & Checkout Routes
# ---------------------------------------------------------------------------
@app.route("/cart")
@login_required
def cart():
    """Display Shopping Cart, 10% quiz coupon option, and Checkout form."""
    email = session["user_email"]
    cart_items = db_get_cart(email)
    user = db_get_user(email) or {}

    subtotal = sum(item["line_total"] for item in cart_items)
    available_coupon = None
    if user.get("quiz_passed") and user.get("coupon_code") and not user.get("coupon_used"):
        available_coupon = user["coupon_code"]

    gst_amount = int((Decimal(subtotal) * GST_RATE).quantize(Decimal("1")))
    grand_total = subtotal + gst_amount

    return render_template(
        "cart.html",
        cart_items=cart_items,
        subtotal=subtotal,
        gst_amount=gst_amount,
        grand_total=grand_total,
        available_coupon=available_coupon,
        user=user,
    )


@app.route("/cart/add/<jewelry_id>", methods=["POST"])
@login_required
def add_to_cart(jewelry_id):
    """Add a jewelry piece to the user's Shopping Cart."""
    validate_csrf()
    item = db_get_jewelry(jewelry_id)
    if not item:
        flash("Jewelry item not found.", "warning")
        return redirect(url_for("collection"))

    db_add_to_cart(session["user_email"], jewelry_id, delta=1)
    flash(f"Added '{item['name']}' to your Shopping Cart.", "success")
    return redirect(request.referrer or url_for("cart"))


@app.route("/cart/update/<jewelry_id>", methods=["POST"])
@login_required
def update_cart(jewelry_id):
    """Increment, decrement, or set quantity of a cart item."""
    validate_csrf()
    email = session["user_email"]
    action = request.form.get("action", "")
    cart_items = db_get_cart(email)
    current_qty = next((i["quantity"] for i in cart_items if i["jewelry_id"] == jewelry_id), 0)

    if action == "inc":
        new_qty = current_qty + 1
    elif action == "dec":
        new_qty = current_qty - 1
    else:
        try:
            new_qty = int(request.form.get("quantity", 1))
        except ValueError:
            new_qty = 1

    db_set_cart_item(email, jewelry_id, new_qty)
    return redirect(url_for("cart"))


@app.route("/cart/remove/<jewelry_id>", methods=["POST"])
@login_required
def remove_from_cart(jewelry_id):
    """Remove a specific piece from the Shopping Cart."""
    validate_csrf()
    db_remove_cart_item(session["user_email"], jewelry_id)
    flash("Item removed from Shopping Cart.", "info")
    return redirect(url_for("cart"))


@app.route("/checkout", methods=["POST"])
@login_required
def checkout():
    """Process bridal order checkout, apply 10% quiz coupon if valid, and send SNS alert."""
    validate_csrf()
    email = session["user_email"]
    cart_items = db_get_cart(email)
    if not cart_items:
        flash("Your Shopping Cart is empty.", "warning")
        return redirect(url_for("collection"))

    shipping_name = request.form.get("shipping_name", "").strip()
    shipping_phone = request.form.get("shipping_phone", "").strip()
    shipping_address = request.form.get("shipping_address", "").strip()
    city = request.form.get("city", "").strip()
    pincode = request.form.get("pincode", "").strip()
    payment_method = request.form.get("payment_method", "UPI / QR Payment").strip()
    entered_coupon = request.form.get("coupon_code", "").strip().upper()

    if not shipping_name or not shipping_phone or not shipping_address or not city or not pincode:
        flash("Please complete all delivery details before placing your order.", "danger")
        return redirect(url_for("cart"))

    user = db_get_user(email) or {}
    subtotal = Decimal(sum(item["line_total"] for item in cart_items))
    discount_percent = 0
    discount_amount = Decimal("0")
    applied_coupon = ""

    if entered_coupon:
        user_coupon = (user.get("coupon_code") or "").upper()
        if (
            user.get("quiz_passed")
            and user_coupon
            and entered_coupon == user_coupon
            and not user.get("coupon_used")
        ):
            discount_percent = QUIZ_DISCOUNT_PERCENT
            discount_amount = (subtotal * Decimal("0.10")).quantize(Decimal("1"))
            applied_coupon = user_coupon
        else:
            flash("The entered coupon code is invalid, already redeemed, or not earned yet.", "warning")
            return redirect(url_for("cart"))

    discounted_subtotal = subtotal - discount_amount
    gst_amount = (discounted_subtotal * GST_RATE).quantize(Decimal("1"))
    total_amount = discounted_subtotal + gst_amount

    order_id = f"ORD-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    created_at = utc_now_iso()

    order_record = {
        "user_email": email,
        "order_id": order_id,
        "items": [
            {
                "jewelry_id": item["jewelry_id"],
                "name": item["name"],
                "price": Decimal(str(item["price"])),
                "quantity": item["quantity"],
                "line_total": Decimal(str(item["line_total"])),
            }
            for item in cart_items
        ],
        "subtotal": subtotal,
        "discount_percent": discount_percent,
        "discount_amount": discount_amount,
        "coupon_applied": applied_coupon,
        "gst_amount": gst_amount,
        "total_amount": total_amount,
        "shipping_name": shipping_name,
        "shipping_phone": shipping_phone,
        "shipping_address": f"{shipping_address}, {city} - {pincode}",
        "payment_method": payment_method,
        "status": "Confirmed",
        "created_at": created_at,
    }

    db_create_order(order_record)
    if applied_coupon:
        db_mark_coupon_used(email)
    db_clear_cart(email)

    item_summary = "\n".join(
        f" - {i['name']} x{i['quantity']} ({format_inr(i['line_total'])})" for i in cart_items
    )
    send_sns_notification(
        subject=f"Order Confirmed {order_id} - Sri Anandha Jewelers",
        message=(
            f"New South Indian Wedding Jewelry Order Confirmed!\n\n"
            f"Order ID: {order_id}\n"
            f"Customer: {shipping_name} ({email})\n"
            f"Phone: {shipping_phone}\n"
            f"Delivery Address: {order_record['shipping_address']}\n"
            f"Payment Method: {payment_method}\n"
            f"Coupon Applied: {applied_coupon or 'None'}\n"
            f"Grand Total (incl. 3% GST): {format_inr(total_amount)}\n\n"
            f"Items:\n{item_summary}"
        ),
    )

    flash(
        f"Order {order_id} confirmed! Total paid: {format_inr(total_amount)}. "
        "Thank you for choosing Sri Anandha Jewelers.",
        "success",
    )
    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------------------
# South Indian Jewelry Heritage Quiz & 10% Coupon Route
# ---------------------------------------------------------------------------
@app.route("/quiz", methods=["GET", "POST"])
def quiz():
    """
    Traditional South Indian Jewelry Quiz.
    Passing (>= 5/8) awards a 10% discount coupon saved to the user's DynamoDB profile.
    """
    user = db_get_user(session["user_email"]) if "user_email" in session else None
    result_summary = None

    if request.method == "POST":
        validate_csrf()
        if "user_email" not in session:
            flash("Please log in or register to submit the quiz and save your 10% coupon.", "warning")
            return redirect(url_for("login", next="/quiz"))

        score = 0
        review = []
        for q in QUIZ_QUESTIONS:
            selected = request.form.get(q["id"], "")
            is_correct = selected == q["answer"]
            if is_correct:
                score += 1
            review.append(
                {
                    "question": q["question"],
                    "selected": selected or "Not answered",
                    "correct_answer": q["answer"],
                    "is_correct": is_correct,
                    "explanation": q["explanation"],
                }
            )

        passed = score >= QUIZ_PASS_THRESHOLD
        generated_code = f"SAJ10-{uuid.uuid4().hex[:6].upper()}"
        db_update_user_quiz(session["user_email"], score, passed, generated_code)
        user = db_get_user(session["user_email"])

        if passed:
            coupon_code = user.get("coupon_code", generated_code)
            send_sns_notification(
                subject="10% Bridal Quiz Coupon Unlocked - Sri Anandha Jewelers",
                message=(
                    f"Customer {user['full_name']} ({user['email']}) passed the Traditional "
                    f"Jewelry Quiz with {score}/{len(QUIZ_QUESTIONS)}!\n"
                    f"10% Discount Coupon Saved to Profile: {coupon_code}"
                ),
            )
            flash(
                f"Shabash! You scored {score}/{len(QUIZ_QUESTIONS)}. "
                f"Your 10% coupon ({coupon_code}) is now saved on your Dashboard!",
                "success",
            )
        else:
            flash(
                f"You scored {score}/{len(QUIZ_QUESTIONS)}. "
                f"Score at least {QUIZ_PASS_THRESHOLD}/{len(QUIZ_QUESTIONS)} to unlock the 10% coupon—try again!",
                "warning",
            )

        result_summary = {
            "score": score,
            "total": len(QUIZ_QUESTIONS),
            "passed": passed,
            "review": review,
        }

    return render_template(
        "quiz.html",
        questions=QUIZ_QUESTIONS,
        pass_threshold=QUIZ_PASS_THRESHOLD,
        user=user,
        result_summary=result_summary,
    )


# ---------------------------------------------------------------------------
# User Dashboard Route
# ---------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    """Customer Dashboard displaying profile, saved 10% coupon, wishlist, and order history."""
    email = session["user_email"]
    user = db_get_user(email)
    if not user:
        session.clear()
        flash("Session expired. Please sign in again.", "warning")
        return redirect(url_for("login"))

    orders = db_get_orders(email)
    wishlist_items = db_get_wishlist(email)
    return render_template(
        "dashboard.html",
        user=user,
        orders=orders,
        wishlist_items=wishlist_items,
    )


# ---------------------------------------------------------------------------
# EC2 Health & AWS Integration Status Endpoints
# ---------------------------------------------------------------------------
@app.route("/health")
def health():
    """Lightweight health check endpoint for Amazon EC2 / Load Balancer monitoring."""
    return jsonify(
        {
            "status": "healthy",
            "service": "Sri Anandha Jewelers",
            "storage_mode": STORAGE_MODE,
            "region": AWS_REGION,
        }
    )


@app.route("/aws-status")
def aws_status():
    """Diagnostic view confirming AWS IAM Role, DynamoDB tables, and SNS readiness."""
    status = {
        "storage_mode": STORAGE_MODE,
        "region": AWS_REGION,
        "iam_role_connected": False,
        "iam_identity": "Not connected",
        "sns_configured": bool(SNS_TOPIC_ARN),
        "tables": {},
    }

    if STORAGE_MODE == "dynamodb":
        try:
            sts = boto3.client("sts", region_name=AWS_REGION)
            identity = sts.get_caller_identity()
            arn = identity.get("Arn", "")
            # Mask account ID for safe display while showing IAM role name
            parts = arn.split(":")
            if len(parts) >= 6:
                parts[4] = "****" + parts[4][-4:]
            status["iam_role_connected"] = True
            status["iam_identity"] = ":".join(parts)
        except Exception as exc:
            status["iam_identity"] = f"Unavailable ({type(exc).__name__})"

        ddb_client = boto3.client("dynamodb", region_name=AWS_REGION)
        for tbl_name in [
            USERS_TABLE_NAME,
            JEWELRY_TABLE_NAME,
            WISHLIST_TABLE_NAME,
            CART_TABLE_NAME,
            ORDERS_TABLE_NAME,
        ]:
            try:
                desc = ddb_client.describe_table(TableName=tbl_name)
                status["tables"][tbl_name] = desc["Table"]["TableStatus"]
            except Exception as exc:
                status["tables"][tbl_name] = f"Error: {type(exc).__name__}"

    return jsonify(status)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug_mode)
