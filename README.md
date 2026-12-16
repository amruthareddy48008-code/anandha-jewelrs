# Sri Anandha Jewelers — Virtual South Indian Wedding Jewelry Exhibition & Store

A complete, beginner-friendly **Python Flask** web application for **Sri Anandha Jewelers**, showcasing traditional South Indian wedding jewelry in a virtual exhibition and online store. All customer profiles, jewelry inventory, wishlists, shopping carts, quiz coupons, and orders are stored in **Amazon DynamoDB** via **Boto3**, with **Amazon SNS** notifications, **AWS IAM Role** access control, and **Amazon EC2** deployment support.

---

## 1. Project Features

- **Customer Authentication**: Secure registration, sign-in, and sign-out (`werkzeug.security` password hashing + CSRF token protection on all POST actions).
- **Virtual Jewelry Exhibition & Collection**: Browse 10 curated South Indian bridal pieces (Nagercoil Kemp Harams, Kasu Malas, Manga Malas, Temple Jhumkas, Mattal sets, Ashtalakshmi Oddiyanam, Nagas Vanki, Nethichutti, and Temple Kangans) with category pills, keyword search, weight, purity, gemstones, and heritage origin notes.
- **Bridal Wishlist**: Save favorite ornaments to `SriAnandha_Wishlist` and move them directly to the Shopping Cart with one click.
- **Shopping Cart & Insured Checkout**: Adjust item quantities, review 3% gold GST, apply your 10% quiz coupon, enter delivery details, and place an order saved in `SriAnandha_Orders`.
- **South Indian Traditional Jewelry Quiz (10% Coupon)**: Answer 8 cultural and craftsmanship questions. Scoring **5 or more out of 8** awards a unique **10% discount coupon** (`SAJ10-XXXXXX`), saved permanently under your user profile in `SriAnandha_Users` and displayed on your **User Dashboard**.
- **User Dashboard**: Displays customer profile details, active/redeemed **10% Quiz Discount Coupon** (with one-click copy), wishlist summary, and complete order history.
- **AWS Cloud Integration**:
  - **Amazon DynamoDB** (5 purpose-built tables via Boto3)
  - **Amazon SNS** (automated notifications on registration, quiz coupon unlock, and order confirmation)
  - **AWS IAM** (instance-profile role authentication on EC2—no hardcoded AWS keys)
  - **Amazon EC2** (`/health` and `/aws-status` endpoints + Gunicorn production support)

---

## 2. Cloud Architecture

```mermaid
flowchart LR
    U[Customer Browser] -->|HTTP / HTTPS| EC2[Amazon EC2 - Flask + Gunicorn]
    EC2 -->|IAM Role Credentials| IAM[AWS IAM Instance Profile]
    EC2 -->|Boto3 Resource| DDB[(Amazon DynamoDB - 5 Tables)]
    EC2 -->|Boto3 Client| SNS[Amazon SNS Topic]
    SNS -->|Email Alerts| Admin[Store Owner / Customer]
```

---

## 3. Folder Structure

All HTML files (including embedded `<style>` CSS and `<script>` JavaScript) live inside `templates/`, all Python backend code lives inside `app.py`, and there is **no `static/` folder**:

```text
sri-anandha-jewelers/
├── app.py                  # Complete Flask backend, routes, Boto3 DynamoDB & SNS logic
├── requirements.txt        # Python dependencies (Flask, boto3, Werkzeug, gunicorn)
├── README.md               # Complete project & AWS deployment documentation
└── templates/              # All HTML templates with inline CSS & JavaScript
    ├── base.html           # Shared responsive layout, navbar, SVG jewelry artwork macro
    ├── index.html          # Virtual exhibition landing page & featured highlights
    ├── collection.html     # Full bridal collection with category & search filters
    ├── product_detail.html # Detailed heritage story, weight, stones & purchase actions
    ├── wishlist.html       # Saved wishlist with "Move to Cart"
    ├── cart.html           # Shopping cart, live 10% coupon preview & checkout form
    ├── quiz.html           # 8-question traditional jewelry quiz & instant review
    ├── dashboard.html      # User profile, saved 10% coupon ticket & order history
    ├── login.html          # Customer sign-in page
    └── register.html       # Customer registration page
```

---

## 4. DynamoDB Database Design

Sri Anandha Jewelers uses **5 dedicated Amazon DynamoDB tables**. When `app.py` starts or loads the collection, it automatically seeds the 10 curated South Indian wedding jewelry pieces into `SriAnandha_Jewelry` if the table is empty.

| # | Table Name | Partition Key (Type) | Sort Key (Type) | Key Attributes & Purpose |
|---|---|---|---|---|
| 1 | `SriAnandha_Users` | `email` (`String`) | *None* | Stores `user_id`, `full_name`, `phone`, `password_hash`, `quiz_passed`, `quiz_score`, `coupon_code`, `coupon_discount_percent`, `coupon_used`, `coupon_earned_at`, `created_at`. |
| 2 | `SriAnandha_Jewelry` | `jewelry_id` (`String`) | *None* | Stores catalog items (`SAJ-001`..`SAJ-010`): `name`, `category`, `price`, `weight_grams`, `purity`, `stones`, `region_origin`, `artwork_key`, `description`, `heritage_story`, `featured`, `in_stock`. |
| 3 | `SriAnandha_Wishlist` | `user_email` (`String`) | `jewelry_id` (`String`) | Maps each user to their saved wishlist pieces (`added_at`). Composite key prevents duplicates and enables fast `Query` by `user_email`. |
| 4 | `SriAnandha_Cart` | `user_email` (`String`) | `jewelry_id` (`String`) | Stores active shopping cart items (`quantity`, `added_at`) per customer. |
| 5 | `SriAnandha_Orders` | `user_email` (`String`) | `order_id` (`String`) | Stores completed bridal orders: `items` list, `subtotal`, `discount_percent`, `discount_amount`, `coupon_applied`, `gst_amount`, `total_amount`, `shipping_name`, `shipping_phone`, `shipping_address`, `payment_method`, `status`, `created_at`. |

### Step-by-Step: Create Tables Manually in AWS Console

1. Sign in to the **AWS Management Console** and select your target region (e.g., **Asia Pacific (Mumbai) `ap-south-1`**).
2. Open **DynamoDB** &rarr; Click **Tables** &rarr; Click **Create table**.
3. Create each of the 5 tables with the exact keys below (keep **Table settings: Default settings** / On-Demand capacity for easy Free-Tier/low-traffic billing):

   - **Table 1:**
     - Table name: `SriAnandha_Users`
     - Partition key: `email` (Type: **String**)
     - Sort key: *(leave blank)*
     - Click **Create table**.

   - **Table 2:**
     - Table name: `SriAnandha_Jewelry`
     - Partition key: `jewelry_id` (Type: **String**)
     - Sort key: *(leave blank)*
     - Click **Create table**.

   - **Table 3:**
     - Table name: `SriAnandha_Wishlist`
     - Partition key: `user_email` (Type: **String**)
     - Sort key: `jewelry_id` (Type: **String**)
     - Click **Create table**.

   - **Table 4:**
     - Table name: `SriAnandha_Cart`
     - Partition key: `user_email` (Type: **String**)
     - Sort key: `jewelry_id` (Type: **String**)
     - Click **Create table**.

   - **Table 5:**
     - Table name: `SriAnandha_Orders`
     - Partition key: `user_email` (Type: **String**)
     - Sort key: `order_id` (Type: **String**)
     - Click **Create table**.

4. Wait until all 5 tables show status **Active**.

---

## 5. AWS IAM Role Setup (For EC2 Access)

Never hardcode AWS access keys in `app.py`. Instead, attach an IAM Role to your EC2 instance:

1. Open **AWS IAM Console** &rarr; **Policies** &rarr; **Create policy** &rarr; **JSON** tab.
2. Paste this least-privilege policy (replace `<REGION>` and `<ACCOUNT_ID>` with your AWS region and 12-digit account ID):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "SriAnandhaDynamoDBAccess",
      "Effect": "Allow",
      "Action": [
        "dynamodb:BatchWriteItem",
        "dynamodb:DeleteItem",
        "dynamodb:DescribeTable",
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:Query",
        "dynamodb:Scan",
        "dynamodb:UpdateItem"
      ],
      "Resource": [
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/SriAnandha_Users",
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/SriAnandha_Jewelry",
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/SriAnandha_Wishlist",
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/SriAnandha_Cart",
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/SriAnandha_Orders"
      ]
    },
    {
      "Sid": "SriAnandhaSNSPublish",
      "Effect": "Allow",
      "Action": [
        "sns:Publish"
      ],
      "Resource": "arn:aws:sns:<REGION>:<ACCOUNT_ID>:SriAnandha-Notifications"
    }
  ]
}
```

3. Name the policy `SriAnandhaJewelersAppPolicy`.
4. Go to **IAM** &rarr; **Roles** &rarr; **Create role**:
   - Trusted entity type: **AWS service**
   - Use case: **EC2**
   - Attach `SriAnandhaJewelersAppPolicy`
   - Name the role `SriAnandhaEC2Role` and create it.

---

## 6. Amazon SNS Setup (Order & Coupon Alerts)

1. Open **Amazon SNS Console** (in the same region as DynamoDB, e.g., `ap-south-1`).
2. Click **Topics** &rarr; **Create topic**:
   - Type: **Standard**
   - Name: `SriAnandha-Notifications`
   - Click **Create topic** and copy the **Topic ARN**.
3. Inside the topic, click **Create subscription**:
   - Protocol: **Email**
   - Endpoint: your store/admin email address
4. Open your inbox and click **Confirm subscription** in the AWS confirmation email.
5. Set the Topic ARN in your EC2 environment variable `SNS_TOPIC_ARN`.

---

## 7. Deploying to Amazon EC2

### Step 1: Launch EC2 Instance
1. Open **EC2 Console** &rarr; **Launch instance**.
2. Choose **Amazon Linux 2023** or **Ubuntu 24.04 LTS** (`t2.micro` or `t3.micro` Free Tier).
3. Under **Advanced details &rarr; IAM instance profile**, select **`SriAnandhaEC2Role`**.
4. Configure **Security Group** inbound rules:
   - **SSH (Port 22)**: Your IP
   - **Custom TCP (Port 5000)** (or HTTP Port 80 if proxying via Nginx): Anywhere `0.0.0.0/0`

### Step 2: Install Dependencies & Configure Environment
SSH into your EC2 instance and run:

```bash
# On Amazon Linux 2023:
sudo dnf update -y && sudo dnf install -y python3 python3-pip git

# On Ubuntu:
# sudo apt update && sudo apt install -y python3 python3-venv python3-pip

mkdir -p ~/sri-anandha-jewelers
# Upload app.py, requirements.txt, and templates/ into ~/sri-anandha-jewelers/
cd ~/sri-anandha-jewelers

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Set your environment variables:

```bash
export AWS_REGION="ap-south-1"
export SNS_TOPIC_ARN="arn:aws:sns:ap-south-1:123456789012:SriAnandha-Notifications"
export FLASK_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
export STORAGE_MODE="dynamodb"
```

### Step 3: Run the Application
For quick verification:

```bash
python3 app.py
```

For production with **Gunicorn**:

```bash
gunicorn -w 2 -b 0.0.0.0:5000 app:app
```

Visit `http://<EC2-PUBLIC-IP>:5000` in your browser!
You can also verify connectivity at:
- `http://<EC2-PUBLIC-IP>:5000/health`
- `http://<EC2-PUBLIC-IP>:5000/aws-status`

---

## 8. Local Preview Mode (Without AWS Credentials)

If you want to preview the UI and test registration, wishlist, cart, quiz, and checkout on your local machine before creating AWS tables:

```bash
python -m venv venv
# Windows PowerShell: .\venv\Scripts\Activate.ps1
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
```

Set `STORAGE_MODE=local` and start Flask:

```powershell
# Windows PowerShell
$env:STORAGE_MODE="local"
python app.py
```

```bash
# macOS / Linux
export STORAGE_MODE=local
python3 app.py
```

Open `http://127.0.0.1:5000` in your browser. In `local` mode, data is stored cleanly in `local_data.json` so you can test every workflow immediately; switch `STORAGE_MODE=dynamodb` when deploying to EC2.
