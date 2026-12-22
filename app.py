from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, make_response, g, abort
from flask_sqlalchemy import SQLAlchemy
from flask_caching import Cache
from sqlalchemy.orm import selectinload
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import os, re, json, hashlib, hmac, secrets, sys, smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from dotenv import load_dotenv
load_dotenv()

try:
    from slack_sdk import WebClient as SlackClient
    from slack_sdk.errors import SlackApiError
except ImportError:
    SlackClient = None
    SlackApiError = Exception

app = Flask(__name__)
_db_url = os.environ.get('DATABASE_URL', 'sqlite:///bohubrihi.db')
if _db_url.startswith('postgres://'):
    _db_url = _db_url.replace('postgres://', 'postgresql://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = _db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
if _db_url.startswith('postgresql://'):
    # The Supabase session pooler recycles idle connections; pre_ping
    # detects a dropped connection and reconnects instead of raising.
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True}

IS_PRODUCTION = bool(os.environ.get('RENDER')) or _db_url.startswith('postgresql://')


def load_secret_key():
    """Key that signs login cookies. Never commit it: anyone who has it can forge an admin login."""
    key = os.environ.get('SECRET_KEY', '').strip()
    if len(key) >= 32:
        return key
    if IS_PRODUCTION:
        raise RuntimeError('Set SECRET_KEY to a random value of at least 32 characters in the Render environment.')
    return secrets.token_hex(32)  # local only: logins reset on every restart


app.config['SECRET_KEY'] = load_secret_key()
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = IS_PRODUCTION
print(f"Database: {'PostgreSQL' if _db_url.startswith('postgresql://') else 'SQLite'}", file=sys.stderr)
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', '').strip()
MIN_ADMIN_PASSWORD_LENGTH = 12

db = SQLAlchemy(app)
cache = Cache(app, config={'CACHE_TYPE': 'SimpleCache', 'CACHE_DEFAULT_TIMEOUT': 60})


@app.context_processor
def inject_version():
    import time
    return dict(cache_bust=str(int(time.time())))


@app.context_processor
def inject_current_year():
    return dict(current_year=datetime.utcnow().year)


@app.context_processor
def inject_nav_categories():
    if request.endpoint and (
        request.endpoint.startswith('admin_') or request.endpoint == 'static'
    ):
        return {}
    try:
        cats = Category.query.order_by(Category.sort_order).all()
    except Exception:
        cats = []
    return dict(nav_categories=cats)


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    slug = db.Column(db.String(100), nullable=False, unique=True)
    icon = db.Column(db.String(10), default='🌿')
    sort_order = db.Column(db.Integer, default=0)
    products = db.relationship('Product', backref='category', lazy=True)


product_ingredients = db.Table('product_ingredients',
    db.Column('product_id',   db.Integer, db.ForeignKey('product.id'),     primary_key=True),
    db.Column('ingredient_id', db.Integer, db.ForeignKey('ingredients.id'), primary_key=True),
)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    short_description = db.Column(db.Text, default='')
    description = db.Column(db.Text, default='')
    price = db.Column(db.Float, nullable=False)
    original_price = db.Column(db.Float, nullable=True)
    image = db.Column(db.String(300), default='')
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    in_stock = db.Column(db.Boolean, default=True)
    featured = db.Column(db.Boolean, default=False)
    ingredients = db.Column(db.Text, default='')
    weight = db.Column(db.String(50), default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviews = db.relationship('Review', backref='product', lazy=True)
    linked_ingredients = db.relationship('Ingredient', secondary=product_ingredients,
                                         lazy='subquery', backref=db.backref('products', lazy=True))
    variants = db.relationship('ProductVariant', lazy=True,
                               order_by='ProductVariant.sort_order',
                               cascade='all, delete-orphan')
    images = db.relationship('ProductImage', lazy=True,
                             order_by='ProductImage.sort_order',
                             cascade='all, delete-orphan')


class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    customer_name = db.Column(db.String(100), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, default='')
    approved = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Bundle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default='')
    price = db.Column(db.Float, nullable=False)
    original_price = db.Column(db.Float, nullable=False, default=0)
    image = db.Column(db.String(300), default='')
    in_stock = db.Column(db.Boolean, default=True)
    featured = db.Column(db.Boolean, default=False)
    is_deal = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('BundleItem', backref='bundle', lazy=True, cascade='all, delete-orphan')

    @property
    def savings(self):
        return max(self.original_price - self.price, 0)


class BundleItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    bundle_id = db.Column(db.Integer, db.ForeignKey('bundle.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    product = db.relationship('Product')


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(200), nullable=False)
    customer_email = db.Column(db.String(200), nullable=False)
    customer_phone = db.Column(db.String(50), nullable=False)
    address = db.Column(db.Text, nullable=False)
    city = db.Column(db.String(100), nullable=False)
    items_json = db.Column(db.Text, nullable=False)
    total = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(50), default='pending')
    notes = db.Column(db.Text, default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    @property
    def items(self):
        return json.loads(self.items_json)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(200), nullable=False, unique=True)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SiteSetting(db.Model):
    __tablename__ = 'site_settings'
    key   = db.Column(db.String(100), primary_key=True)
    value = db.Column(db.Text, default='')


class Testimonial(db.Model):
    __tablename__ = 'testimonials'
    id             = db.Column(db.Integer, primary_key=True)
    customer_name  = db.Column(db.String(200), nullable=False)
    customer_photo = db.Column(db.String(300), default='')
    review_text    = db.Column(db.Text, nullable=False)
    star_rating    = db.Column(db.Integer, nullable=False, default=5)
    active         = db.Column(db.Boolean, default=True)
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)


class BeforeAfter(db.Model):
    __tablename__ = 'before_after'
    id           = db.Column(db.Integer, primary_key=True)
    before_image = db.Column(db.String(300), default='')
    after_image  = db.Column(db.String(300), default='')
    caption      = db.Column(db.String(300), default='')
    active       = db.Column(db.Boolean, default=True)
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)


class BlogPost(db.Model):
    __tablename__ = 'blog_posts'
    id          = db.Column(db.Integer, primary_key=True)
    title       = db.Column(db.String(300), nullable=False)
    slug        = db.Column(db.String(300), nullable=False, unique=True)
    cover_image = db.Column(db.String(300), default='')
    body        = db.Column(db.Text, default='')
    published   = db.Column(db.Boolean, default=False)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)


class Page(db.Model):
    __tablename__ = 'pages'
    slug       = db.Column(db.String(100), primary_key=True)
    title      = db.Column(db.String(200), nullable=False)
    body       = db.Column(db.Text, default='')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)


class Ingredient(db.Model):
    __tablename__ = 'ingredients'
    id          = db.Column(db.Integer, primary_key=True)
    name        = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default='')
    benefits    = db.Column(db.Text, default='')
    source      = db.Column(db.String(200), default='')
    image       = db.Column(db.String(300), default='')
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)


class ProductFAQ(db.Model):
    __tablename__ = 'product_faqs'
    id         = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    question   = db.Column(db.String(400), nullable=False)
    answer     = db.Column(db.Text, nullable=False)
    sort_order = db.Column(db.Integer, default=0)


class ProductVariant(db.Model):
    __tablename__ = 'product_variants'
    id             = db.Column(db.Integer, primary_key=True)
    product_id     = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    label          = db.Column(db.String(100), nullable=False)
    price          = db.Column(db.Float, nullable=False)
    original_price = db.Column(db.Float, nullable=True)
    in_stock       = db.Column(db.Boolean, default=True)
    sort_order     = db.Column(db.Integer, default=0)


class ProductImage(db.Model):
    __tablename__ = 'product_images'
    id         = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    image_url  = db.Column(db.String(500), nullable=False)
    sort_order = db.Column(db.Integer, default=0)
    is_primary = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


SLACK_BOT_TOKEN = os.environ.get('SLACK_BOT_TOKEN', '')
SLACK_CHANNEL   = 'C0B2PQWLSR4'

SMTP_HOST     = os.environ.get('SMTP_HOST', '').strip()
SMTP_PORT     = os.environ.get('SMTP_PORT', '').strip()
SMTP_USER     = os.environ.get('SMTP_USER', '').strip()
SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD', '').strip()
SMTP_FROM     = os.environ.get('SMTP_FROM', '').strip()


def notify_slack_order(order, items):
    if not SlackClient:
        print("Slack: slack_sdk not installed", file=sys.stderr)
        return
    if not SLACK_BOT_TOKEN:
        print("Slack: SLACK_BOT_TOKEN env var not set", file=sys.stderr)
        return
    try:
        total_qty = sum(i['qty'] for i in items)
        lines = []
        for idx, item in enumerate(items, 1):
            weight = ""
            if item.get('type') != 'bundle':
                p = Product.query.get(item['id'])
                weight = f" {p.weight}" if p and p.weight else ""
            else:
                weight = " (Bundle)"
            lines.append(f"{idx}.{item['name']}{weight} - {item['qty']} pcs")
        text = (
            f"#{order.id}\n\n"
            f"Amount due (COD): {order.total:.0f}tk\n\n"
            f"Name: {order.customer_name}\n\n"
            f"Number: {order.customer_phone}\n\n"
            f"Address:\n"
            f"Area: {order.address}\n"
            f"District: {order.city}\n\n"
            f"Product list:\n"
            + "\n".join(lines) +
            f"\n\nTotal Products: {total_qty} pcs"
        )
        SlackClient(token=SLACK_BOT_TOKEN).chat_postMessage(channel=SLACK_CHANNEL, text=text)
        print(f"Slack: order #{order.id} notification sent", file=sys.stderr)
    except Exception as e:
        print(f"Slack error for order #{order.id}: {e}", file=sys.stderr)


def send_order_confirmation_email(order, items):
    if not (SMTP_HOST and SMTP_PORT and SMTP_USER and SMTP_PASSWORD and SMTP_FROM):
        print("Email: SMTP env vars not fully configured, skipping confirmation email", file=sys.stderr)
        return
    try:
        rows = "".join(
            f"<tr>"
            f"<td style='padding:8px 12px; border-bottom:1px solid #e2e8f0;'>{item['name']}</td>"
            f"<td style='padding:8px 12px; border-bottom:1px solid #e2e8f0; text-align:center;'>{item['qty']}</td>"
            f"<td style='padding:8px 12px; border-bottom:1px solid #e2e8f0; text-align:right;'>৳{item['price']:.0f}</td>"
            f"</tr>"
            for item in items
        )
        html = f"""
        <div style="font-family:Arial,sans-serif; max-width:600px; margin:0 auto; color:#1e293b;">
          <div style="background:#134e4a; padding:24px; text-align:center;">
            <h1 style="color:#fff; margin:0; font-size:1.4rem;">Bohubrihi Organics</h1>
          </div>
          <div style="padding:24px;">
            <h2 style="font-size:1.15rem; margin-top:0;">Thank you, {order.customer_name}!</h2>
            <p>Your order <strong>#{order.id}</strong> has been received and is being processed.</p>
            <table style="width:100%; border-collapse:collapse; margin:16px 0;">
              <thead>
                <tr style="background:#f0fdfa;">
                  <th style="padding:8px 12px; text-align:left;">Item</th>
                  <th style="padding:8px 12px; text-align:center;">Qty</th>
                  <th style="padding:8px 12px; text-align:right;">Price</th>
                </tr>
              </thead>
              <tbody>{rows}</tbody>
              <tfoot>
                <tr>
                  <td colspan="2" style="padding:10px 12px; text-align:right; font-weight:700;">Amount Due (COD)</td>
                  <td style="padding:10px 12px; text-align:right; font-weight:700; color:#134e4a;">৳{order.total:.0f}</td>
                </tr>
              </tfoot>
            </table>
            <h3 style="font-size:1rem; margin-bottom:6px;">Delivery Address</h3>
            <p style="margin:0; color:#475569;">{order.address}<br>{order.city}<br>{order.customer_phone}</p>
          </div>
          <div style="background:#f8fafc; padding:16px 24px; text-align:center; font-size:.82rem; color:#64748b;">
            Bohubrihi Organic Skincare &middot; Cash on Delivery across Bangladesh
          </div>
        </div>
        """
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"Order #{order.id} Confirmed — Bohubrihi Organics"
        msg['From'] = SMTP_FROM
        msg['To'] = order.customer_email
        msg.attach(MIMEText(html, 'html'))

        port = int(SMTP_PORT)
        if port == 465:
            with smtplib.SMTP_SSL(SMTP_HOST, port) as server:
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.sendmail(SMTP_FROM, [order.customer_email], msg.as_string())
        else:
            with smtplib.SMTP(SMTP_HOST, port) as server:
                server.starttls()
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.sendmail(SMTP_FROM, [order.customer_email], msg.as_string())
        print(f"Email: confirmation sent for order #{order.id} to {order.customer_email}", file=sys.stderr)
    except Exception as e:
        print(f"Email error for order #{order.id}: {e}", file=sys.stderr)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


SUPABASE_URL = os.environ.get('SUPABASE_URL', '').strip()
SUPABASE_KEY = os.environ.get('SUPABASE_KEY', '').strip()
SUPABASE_BUCKET = 'product-images'
SUPABASE_MARKER = f'/object/public/{SUPABASE_BUCKET}/'

R2_ACCOUNT_ID = os.environ.get('R2_ACCOUNT_ID', '').strip()
R2_ACCESS_KEY_ID = os.environ.get('R2_ACCESS_KEY_ID', '').strip()
R2_SECRET_ACCESS_KEY = os.environ.get('R2_SECRET_ACCESS_KEY', '').strip()
R2_BUCKET = os.environ.get('R2_BUCKET', '').strip()
R2_ENDPOINT_URL = os.environ.get('R2_ENDPOINT_URL', '').strip()
R2_PUBLIC_URL = os.environ.get('R2_PUBLIC_URL', '').strip().rstrip('/')


def _log(msg):
    print(f"[Storage] {msg}", file=sys.stderr, flush=True)


# Kept only so images still hosted on Supabase (pre-migration) can be
# looked up by image_url()/delete_uploaded_image() below. New uploads go to R2.
supabase_client = None
if SUPABASE_URL and SUPABASE_KEY:
    try:
        from supabase import create_client
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
        _log(f"Supabase client created OK (legacy bucket '{SUPABASE_BUCKET}').")
    except Exception as e:
        import traceback
        _log(f"ERROR: failed to create Supabase client. {type(e).__name__}: {e}")
        traceback.print_exc(file=sys.stderr)
        supabase_client = None

r2_client = None
if R2_ACCOUNT_ID and R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY and R2_BUCKET and R2_ENDPOINT_URL and R2_PUBLIC_URL:
    try:
        import boto3
        from botocore.client import Config
        r2_client = boto3.client(
            's3',
            endpoint_url=R2_ENDPOINT_URL,
            aws_access_key_id=R2_ACCESS_KEY_ID,
            aws_secret_access_key=R2_SECRET_ACCESS_KEY,
            config=Config(signature_version='s3v4'),
            region_name='auto',
        )
        _log(f"R2 client created OK. Target bucket: '{R2_BUCKET}'")
    except Exception as e:
        import traceback
        _log(f"ERROR: failed to create R2 client, falling back to local uploads. "
             f"{type(e).__name__}: {e}")
        traceback.print_exc(file=sys.stderr)
        r2_client = None
else:
    missing = [name for name, val in [
        ('R2_ACCOUNT_ID', R2_ACCOUNT_ID), ('R2_ACCESS_KEY_ID', R2_ACCESS_KEY_ID),
        ('R2_SECRET_ACCESS_KEY', R2_SECRET_ACCESS_KEY), ('R2_BUCKET', R2_BUCKET),
        ('R2_ENDPOINT_URL', R2_ENDPOINT_URL), ('R2_PUBLIC_URL', R2_PUBLIC_URL),
    ] if not val]
    _log(f"R2 not configured (missing env var(s): {', '.join(missing)}). Using local static/uploads/.")


def _unique_filename(original_filename):
    filename = secure_filename(original_filename)
    base, ext = os.path.splitext(filename)
    return f"{base}_{int(datetime.utcnow().timestamp())}{ext}"


def save_uploaded_image(file_storage):
    """Upload an image to R2 and return its public URL.
    Returns '' if R2 is not configured or the upload fails."""
    if not file_storage or not file_storage.filename or not allowed_file(file_storage.filename):
        return ''
    filename = _unique_filename(file_storage.filename)

    if not r2_client:
        _log(f"Cannot save '{filename}': R2 not configured.")
        return ''

    try:
        file_bytes = file_storage.read()
        content_type = file_storage.mimetype or 'application/octet-stream'
        _log(f"Uploading '{filename}' ({len(file_bytes)} bytes, {content_type}) "
             f"to R2 bucket '{R2_BUCKET}'...")
        r2_client.put_object(Bucket=R2_BUCKET, Key=filename, Body=file_bytes, ContentType=content_type)
        url = f'{R2_PUBLIC_URL}/{filename}'
        _log(f"Upload OK: {url}")
        return url
    except Exception as e:
        import traceback
        _log(f"ERROR: upload failed for '{filename}' in R2 bucket '{R2_BUCKET}'. "
             f"{type(e).__name__}: {e}")
        traceback.print_exc(file=sys.stderr)
        return ''


def delete_uploaded_image(image_value):
    """Delete a previously saved image: an R2 public URL, a legacy Supabase
    public URL, or a local filename."""
    if not image_value:
        return
    if R2_PUBLIC_URL and image_value.startswith(R2_PUBLIC_URL + '/'):
        if not r2_client:
            _log(f"Can't delete R2 image '{image_value}': no client configured.")
            return
        try:
            key = image_value[len(R2_PUBLIC_URL) + 1:]
            r2_client.delete_object(Bucket=R2_BUCKET, Key=key)
            _log(f"Deleted '{key}' from R2 bucket '{R2_BUCKET}'.")
        except Exception as e:
            import traceback
            _log(f"ERROR: R2 delete failed for '{image_value}'. {type(e).__name__}: {e}")
            traceback.print_exc(file=sys.stderr)
    elif image_value.startswith('http://') or image_value.startswith('https://'):
        if not supabase_client:
            _log(f"Can't delete remote image '{image_value}': no legacy Supabase client configured.")
            return
        try:
            if SUPABASE_MARKER in image_value:
                path = image_value.split(SUPABASE_MARKER, 1)[1]
                supabase_client.storage.from_(SUPABASE_BUCKET).remove([path])
                _log(f"Deleted '{path}' from legacy Supabase bucket '{SUPABASE_BUCKET}'.")
            else:
                _log(f"WARNING: '{image_value}' doesn't match expected bucket path, skipping delete.")
        except Exception as e:
            import traceback
            _log(f"ERROR: Supabase delete failed for '{image_value}'. {type(e).__name__}: {e}")
            traceback.print_exc(file=sys.stderr)
    else:
        local_path = os.path.join(app.config['UPLOAD_FOLDER'], image_value)
        if os.path.exists(local_path):
            os.remove(local_path)


@app.template_global()
def image_url(image):
    if not image:
        return ''
    if image.startswith('http://') or image.startswith('https://'):
        if R2_PUBLIC_URL and SUPABASE_MARKER in image:
            # Pre-migration DB rows still hold Supabase URLs; every file was
            # copied to R2 under the same key, so translate on read instead
            # of rewriting the database.
            filename = image.split(SUPABASE_MARKER, 1)[1]
            return f'{R2_PUBLIC_URL}/{filename}'
        return image
    return url_for('static', filename='uploads/' + image)


@app.template_global()
def sized_image_url(image, width=None, quality=None):
    # R2 has no built-in resize transform (unlike Supabase's ?width=&quality=).
    # Serving full-size images until Cloudflare Image Resizing is wired up.
    return image_url(image)


def hash_password(pw):
    return hashlib.sha256(pw.encode()).hexdigest()


def check_password(pw, h):
    return hash_password(pw) == h


def saved_admin_password_hash():
    """Hash of the password set on the admin Settings page, if it is still in force.

    Changing ADMIN_PASSWORD in the environment afterwards overrides the saved
    password, so a forgotten password can always be reset from Render.
    """
    saved = get_setting('admin_password_hash')
    env_at_change = get_setting('admin_password_env_hash')
    if saved and env_at_change and check_password_hash(env_at_change, ADMIN_PASSWORD):
        return saved
    return None


def check_admin_password(pw):
    if len(ADMIN_PASSWORD) < MIN_ADMIN_PASSWORD_LENGTH:
        return False
    saved = saved_admin_password_hash()
    if saved:
        return check_password_hash(saved, pw)
    return hmac.compare_digest(pw.encode(), ADMIN_PASSWORD.encode())


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated


SETTING_KEYS = [
    'announcement_text', 'announcement_active',
    'hero_headline', 'hero_subheadline', 'hero_button_text',
    'hero_button_link', 'hero_image_url',
    'hero_headline_2', 'hero_subheadline_2', 'hero_button_text_2',
    'hero_button_link_2', 'hero_image_url_2',
    'hero_headline_3', 'hero_subheadline_3', 'hero_button_text_3',
    'hero_button_link_3', 'hero_image_url_3',
    'social_facebook', 'social_instagram', 'social_tiktok', 'social_youtube',
]

PAGE_SLUGS = [
    ('faq',      'FAQ'),
    ('shipping', 'Shipping Policy'),
    ('returns',  'Returns Policy'),
    ('about',    'About Us'),
]


def get_all_settings():
    if 'site_settings' not in g:
        rows = SiteSetting.query.all()
        g.site_settings = {s.key: s.value for s in rows}
    return g.site_settings


@app.template_global()
def get_setting(key, default=''):
    return get_all_settings().get(key, default)


def set_setting(key, value):
    s = SiteSetting.query.get(key)
    if s:
        s.value = value
    else:
        db.session.add(SiteSetting(key=key, value=value))


def _slugify(text):
    slug = re.sub(r'[^\w\s-]', '', text.lower().strip())
    return re.sub(r'[\s_-]+', '-', slug).strip('-')


def _unique_blog_slug(title, exclude_id=None):
    base = _slugify(title)
    slug, n = base, 1
    while True:
        q = BlogPost.query.filter_by(slug=slug)
        if exclude_id:
            q = q.filter(BlogPost.id != exclude_id)
        if not q.first():
            return slug
        slug = f'{base}-{n}'
        n += 1


def _seed_pages():
    for slug, title in PAGE_SLUGS:
        if not Page.query.get(slug):
            db.session.add(Page(slug=slug, title=title, body=''))
    db.session.commit()


def seed_data():
    if Category.query.count() == 0:
        categories = [
            Category(name='Soaps', slug='soaps', icon='🧼', sort_order=1),
            Category(name='Face Care', slug='face-care', icon='✨', sort_order=2),
            Category(name='Creams & Lotions', slug='creams', icon='🧴', sort_order=3),
            Category(name='Hair Care', slug='hair-care', icon='💆', sort_order=4),
            Category(name='Body Care', slug='body-care', icon='🛁', sort_order=5),
            Category(name='Essential Oils', slug='essential-oils', icon='🌸', sort_order=6),
            Category(name='Gift Sets', slug='gift-sets', icon='🎁', sort_order=7),
        ]
        db.session.add_all(categories)
        db.session.commit()

        sample_products = [
            Product(name='Neem & Turmeric Soap', description='Antibacterial handcrafted soap with neem leaf extract and turmeric. Ideal for acne-prone skin.', price=180, original_price=220, category_id=1, featured=True, weight='100g'),
            Product(name='Rose Petal Soap', description='Luxurious soap infused with real rose petals and rose water for soft, fragrant skin.', price=200, category_id=1, weight='100g'),
            Product(name='Charcoal Detox Soap', description='Deep cleansing activated charcoal soap to draw out impurities from pores.', price=220, original_price=260, category_id=1, weight='100g'),
            Product(name='Aloe Vera Face Gel', description='Lightweight, soothing gel for all skin types. Hydrates and calms irritated skin.', price=350, category_id=2, featured=True, weight='100ml'),
            Product(name='Turmeric Face Mask', description='Brightening face mask with organic turmeric, multani mati, and sandalwood powder.', price=280, category_id=2, weight='50g'),
            Product(name='Rose Water Toner', description='Pure, alcohol-free rose water toner to refresh and balance skin pH.', price=250, original_price=300, category_id=2, weight='150ml'),
            Product(name='Shea Butter Body Lotion', description='Rich, nourishing lotion with shea butter and coconut oil for deeply moisturized skin.', price=400, category_id=3, featured=True, weight='200ml'),
            Product(name='Almond & Honey Cream', description='Intensive moisturizing cream with sweet almond oil and natural honey extracts.', price=380, category_id=3, weight='100g'),
            Product(name='Onion Hair Oil', description='Clinically proven onion extract hair oil for hair fall control and growth.', price=320, original_price=380, category_id=4, featured=True, weight='100ml'),
            Product(name='Amla & Bhringraj Hair Mask', description='Protein-rich hair mask to restore shine and strengthen hair from roots.', price=350, category_id=4, weight='200g'),
            Product(name='Coconut Milk Shampoo', description='Sulfate-free shampoo with coconut milk and argan oil for silky, frizz-free hair.', price=420, category_id=4, weight='200ml'),
            Product(name='Coffee Body Scrub', description='Exfoliating body scrub with fine coffee grounds and coconut oil for smooth skin.', price=360, category_id=5, weight='200g'),
            Product(name='Lavender Bath Salts', description='Relaxing Himalayan pink salt bath soak infused with lavender essential oil.', price=280, category_id=5, weight='300g'),
            Product(name='Tea Tree Essential Oil', description='100% pure therapeutic grade tea tree oil. Antiseptic and skin-clearing properties.', price=450, category_id=6, weight='15ml'),
            Product(name='Skincare Starter Kit', description='Perfect gift set with soap, toner, face mask, and moisturizer. Great for beginners.', price=950, original_price=1200, category_id=7, featured=True),
        ]
        db.session.add_all(sample_products)
        db.session.commit()


# ─── Store Routes ────────────────────────────────────────────────────────────

@app.route('/')
@cache.cached(timeout=60)
def index():
    featured = Product.query.options(
        selectinload(Product.category),
        selectinload(Product.variants),
    ).filter_by(featured=True, in_stock=True).limit(4).all()
    featured_bundles = Bundle.query.filter_by(featured=True, in_stock=True).all()
    testimonials     = Testimonial.query.filter_by(active=True).order_by(Testimonial.created_at.desc()).all()
    return render_template('store/index.html',
                           featured=featured,
                           featured_bundles=featured_bundles,
                           testimonials=testimonials)


@app.route('/shop')
@cache.cached(timeout=60, query_string=True)
def shop():
    categories = Category.query.order_by(Category.sort_order).all()
    cat_slug = request.args.get('category', '')
    search = request.args.get('q', '').strip()
    query = Product.query.filter_by(in_stock=True)
    active_cat = None
    if cat_slug:
        active_cat = Category.query.filter_by(slug=cat_slug).first()
        if active_cat:
            query = query.filter_by(category_id=active_cat.id)
    if search:
        query = query.filter(Product.name.ilike(f'%{search}%'))
    products = query.order_by(Product.created_at.desc()).all()
    bundles = Bundle.query.filter_by(in_stock=True).order_by(Bundle.created_at.desc()).all() \
        if not active_cat and not search else []
    return render_template('store/shop.html', products=products, categories=categories,
                           active_cat=active_cat, search=search, bundles=bundles)


@app.route('/product/<int:pid>')
@cache.cached(timeout=60, unless=lambda: bool(session.get('_flashes')))
def product_detail(pid):
    product = Product.query.get_or_404(pid)
    variants = ProductVariant.query.filter_by(product_id=pid).order_by(ProductVariant.sort_order).all()
    product_images = ProductImage.query.filter_by(product_id=pid).order_by(ProductImage.sort_order).all()
    related = Product.query.filter_by(category_id=product.category_id, in_stock=True)\
                           .filter(Product.id != pid).limit(4).all()
    reviews = Review.query.filter_by(product_id=pid, approved=True)\
                          .order_by(Review.created_at.desc()).all()
    avg_rating = round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else None
    faqs = ProductFAQ.query.filter_by(product_id=pid).order_by(ProductFAQ.sort_order).all()
    return render_template('store/product.html', product=product, variants=variants,
                           product_images=product_images, related=related,
                           reviews=reviews, avg_rating=avg_rating, faqs=faqs)


@app.route('/bundle/<int:bid>')
@cache.cached(timeout=60)
def bundle_detail(bid):
    bundle = Bundle.query.get_or_404(bid)
    return render_template('store/bundle.html', bundle=bundle)


@app.route('/product/<int:pid>/review', methods=['POST'])
def submit_review(pid):
    Product.query.get_or_404(pid)
    name = request.form.get('customer_name', '').strip()
    try:
        rating = int(request.form.get('rating', 0))
    except ValueError:
        rating = 0
    comment = request.form.get('comment', '').strip()
    if not name or not 1 <= rating <= 5:
        flash('Please provide your name and a star rating.', 'error')
        return redirect(url_for('product_detail', pid=pid))
    db.session.add(Review(product_id=pid, customer_name=name,
                          rating=rating, comment=comment))
    db.session.commit()
    flash('Thank you! Your review will appear after approval.', 'success')
    return redirect(url_for('product_detail', pid=pid))


@app.route('/cart')
def cart():
    return render_template('store/cart.html')


def price_cart(cart):
    """Rebuild a browser cart from the database.

    Names, prices and stock come from our own records; the browser is only
    trusted for which item and how many. Returns (items, changed), where
    changed means the customer was shown something different. Raises
    ValueError if the cart is malformed.
    """
    if not isinstance(cart, list):
        raise ValueError('cart is not a list')
    items, changed = [], False
    for line in cart:
        if not isinstance(line, dict):
            raise ValueError('cart line is not an object')
        item_id, qty = line.get('id'), line.get('qty')
        if type(item_id) is not int or type(qty) is not int or not 1 <= qty <= 1000:
            raise ValueError('bad id or quantity')

        if line.get('type') == 'bundle':
            record, kind, category = db.session.get(Bundle, item_id), 'bundle', 'Bundle'
        else:
            record, kind, category = db.session.get(Product, item_id), 'product', None
        if not record or not record.in_stock:
            changed = True
            continue

        name, price = record.name, record.price
        if kind == 'product':
            category = record.category.name
            # The storefront puts the chosen size in the name: "Product – 100ml".
            # Quick-add cards send the plain name at the base price.
            wanted = ' '.join(str(line.get('name', '')).split())
            if record.variants and wanted != ' '.join(record.name.split()):
                variant = next((v for v in record.variants
                                if ' '.join(f'{record.name} – {v.label}'.split()) == wanted), None)
                if not variant or not variant.in_stock:
                    changed = True
                    continue
                name, price = f'{record.name} – {variant.label.strip()}', variant.price

        if line.get('price') != price:
            changed = True
        items.append({'id': item_id, 'name': name, 'price': price, 'image': image_url(record.image),
                      'cat': category, 'type': kind, 'qty': qty})
    return items, changed


def render_checkout(updated_cart=None):
    orig_prices = {}
    for p in Product.query.with_entities(Product.id, Product.price, Product.original_price).all():
        if p.original_price and p.original_price > p.price:
            orig_prices[f'product_{p.id}'] = p.original_price
    for b in Bundle.query.with_entities(Bundle.id, Bundle.price, Bundle.original_price).all():
        if b.original_price and b.original_price > b.price:
            orig_prices[f'bundle_{b.id}'] = b.original_price
    return render_template('store/checkout.html', orig_prices=orig_prices, updated_cart=updated_cart)


@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if request.method == 'POST':
        cart_data = request.form.get('cart_data', '[]')
        try:
            items, changed = price_cart(json.loads(cart_data))
        except ValueError:
            flash('Invalid cart data.', 'error')
            return redirect(url_for('cart'))
        if changed:
            # Never charge an amount the customer has not seen.
            return render_checkout(updated_cart=items)
        if not items:
            flash('Your cart is empty.', 'error')
            return redirect(url_for('cart'))
        subtotal = sum(i['price'] * i['qty'] for i in items)
        zone = request.form.get('zone', '').strip().lower()
        if subtotal >= 2500:
            delivery = 0
        elif zone == 'dhaka':
            delivery = 70
        elif zone == 'sub-urban':
            delivery = 100
        else:
            delivery = 130
        total = subtotal + delivery
        order = Order(
            customer_name=request.form['name'],
            customer_email=request.form['email'],
            customer_phone=request.form['phone'],
            address=request.form['address'],
            city=request.form['city'],
            items_json=json.dumps(items),
            total=total,
            notes=request.form.get('notes', '')
        )
        if session.get('user_id'):
            order.user_id = session['user_id']
        db.session.add(order)
        db.session.commit()
        notify_slack_order(order, items)
        send_order_confirmation_email(order, items)
        session['my_orders'] = (session.get('my_orders', []) + [order.id])[-10:]
        return redirect(url_for('order_success', oid=order.id))
    return render_checkout()


@app.route('/about')
def about():
    page = Page.query.get('about')
    return render_template('store/page.html', page=page)


@app.route('/faq')
def faq():
    page = Page.query.get('faq')
    return render_template('store/page.html', page=page)


@app.route('/shipping')
def shipping():
    page = Page.query.get('shipping')
    return render_template('store/page.html', page=page)


@app.route('/returns')
def returns():
    page = Page.query.get('returns')
    return render_template('store/page.html', page=page)


@app.route('/blog')
def blog_index():
    posts = BlogPost.query.filter_by(published=True).order_by(BlogPost.created_at.desc()).all()
    return render_template('store/blog.html', posts=posts)


@app.route('/blog/<slug>')
def blog_post(slug):
    post = BlogPost.query.filter_by(slug=slug, published=True).first_or_404()
    return render_template('store/blog_post.html', post=post)


@app.route('/sitemap.xml')
def sitemap():
    base = request.url_root.rstrip('/')
    pages = [
        {'loc': base + '/',      'priority': '1.0', 'changefreq': 'weekly'},
        {'loc': base + '/shop',  'priority': '0.9', 'changefreq': 'daily'},
        {'loc': base + '/about', 'priority': '0.6', 'changefreq': 'monthly'},
    ]
    for cat in Category.query.order_by(Category.sort_order).all():
        pages.append({'loc': f"{base}/shop?category={cat.slug}",
                      'priority': '0.8', 'changefreq': 'weekly'})
    for p in Product.query.filter_by(in_stock=True).order_by(Product.id).all():
        pages.append({'loc': f"{base}/product/{p.id}",
                      'lastmod': p.created_at.strftime('%Y-%m-%d'),
                      'priority': '0.7', 'changefreq': 'monthly'})
    for b in Bundle.query.filter_by(in_stock=True).order_by(Bundle.id).all():
        pages.append({'loc': f"{base}/bundle/{b.id}",
                      'lastmod': b.created_at.strftime('%Y-%m-%d'),
                      'priority': '0.7', 'changefreq': 'monthly'})

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p in pages:
        lines.append('  <url>')
        lines.append(f'    <loc>{p["loc"]}</loc>')
        if 'lastmod' in p:
            lines.append(f'    <lastmod>{p["lastmod"]}</lastmod>')
        lines.append(f'    <changefreq>{p["changefreq"]}</changefreq>')
        lines.append(f'    <priority>{p["priority"]}</priority>')
        lines.append('  </url>')
    lines.append('</urlset>')

    resp = make_response('\n'.join(lines))
    resp.headers['Content-Type'] = 'application/xml'
    return resp


@app.route('/order-success/<int:oid>')
def order_success(oid):
    # Order numbers are easy to guess, so only show an order to the browser that
    # placed it or the account it belongs to.
    order = db.session.get(Order, oid)
    user_id = session.get('user_id')
    if not order or not (oid in session.get('my_orders', []) or (user_id and order.user_id == user_id)):
        abort(404)
    return render_template('store/order_success.html', order=order)


@app.route('/register', methods=['GET', 'POST'])
def store_register():
    if session.get('user_id'):
        return redirect(url_for('store_account'))
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        if not name or not email or not password:
            flash('Please fill in all fields.', 'error')
        elif password != confirm_password:
            flash('Passwords do not match.', 'error')
        elif len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
        elif User.query.filter_by(email=email).first():
            flash('An account with this email already exists.', 'error')
        else:
            user = User(name=name, email=email, password_hash=hash_password(password))
            db.session.add(user)
            db.session.commit()
            session['user_id'] = user.id
            flash(f'Welcome, {user.name}!', 'success')
            return redirect(url_for('store_account'))
    return render_template('store/register.html')


@app.route('/login', methods=['GET', 'POST'])
def store_login():
    if session.get('user_id'):
        return redirect(url_for('store_account'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        user = User.query.filter_by(email=email).first()
        if user and check_password(password, user.password_hash):
            session['user_id'] = user.id
            next_url = request.form.get('next') or url_for('store_account')
            return redirect(next_url)
        flash('Invalid email or password.', 'error')
    next_url = request.args.get('next', '')
    return render_template('store/login.html', next_url=next_url)


@app.route('/logout')
def store_logout():
    session.pop('user_id', None)
    return redirect(url_for('index'))


@app.route('/account')
def store_account():
    if not session.get('user_id'):
        return redirect(url_for('store_login', next=url_for('store_account')))
    user = User.query.get(session['user_id'])
    if not user:
        session.pop('user_id', None)
        return redirect(url_for('store_login'))
    orders = Order.query.filter_by(user_id=user.id).order_by(Order.created_at.desc()).all()
    return render_template('store/account.html', user=user, orders=orders)


# ─── Admin Routes ─────────────────────────────────────────────────────────────

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_dashboard'))
    error = None
    if request.method == 'POST':
        pw = request.form.get('password', '')
        if check_admin_password(pw):
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        if len(ADMIN_PASSWORD) < MIN_ADMIN_PASSWORD_LENGTH:
            error = f'Admin login is off until ADMIN_PASSWORD ({MIN_ADMIN_PASSWORD_LENGTH}+ characters) is set on the server.'
        else:
            error = 'Wrong password. Try again.'
    return render_template('admin/login.html', error=error)


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))


@app.route('/admin')
@admin_required
def admin_dashboard():
    total_products = Product.query.count()
    total_orders   = Order.query.filter(Order.status != 'cancelled').count()
    pending_orders = Order.query.filter_by(status='pending').count()
    revenue        = db.session.query(db.func.sum(Order.total)) \
                                .filter(Order.status.in_(['confirmed', 'shipped', 'delivered'])) \
                                .scalar() or 0
    status_filter  = request.args.get('status', '')
    q = Order.query.filter_by(status=status_filter) if status_filter else Order.query
    orders = q.order_by(Order.created_at.desc()).limit(15).all()
    status_counts = {s: Order.query.filter_by(status=s).count()
                     for s in ('pending', 'confirmed', 'shipped', 'delivered', 'cancelled')}
    return render_template('admin/dashboard.html',
                           total_products=total_products,
                           total_orders=total_orders,
                           pending_orders=pending_orders,
                           revenue=revenue,
                           orders=orders,
                           status_filter=status_filter,
                           status_counts=status_counts)


@app.route('/admin/products')
@admin_required
def admin_products():
    categories = Category.query.order_by(Category.sort_order).all()
    cat_id = request.args.get('cat', type=int)
    if cat_id:
        products = Product.query.filter_by(category_id=cat_id).order_by(Product.name).all()
    else:
        products = Product.query.order_by(Product.category_id, Product.name).all()
    return render_template('admin/products.html', products=products, categories=categories, cat_id=cat_id)


@app.route('/admin/products/add', methods=['GET', 'POST'])
@admin_required
def admin_add_product():
    categories = Category.query.order_by(Category.sort_order).all()
    all_ingredients = Ingredient.query.order_by(Ingredient.name).all()
    if request.method == 'POST':
        image_filename = save_uploaded_image(request.files.get('image'))
        orig = request.form.get('original_price', '').strip()
        product = Product(
            name=request.form['name'],
            short_description=request.form.get('short_description', ''),
            description=request.form.get('description', ''),
            price=float(request.form['price']),
            original_price=float(orig) if orig else None,
            image=image_filename,
            category_id=int(request.form['category_id']),
            in_stock=bool(request.form.get('in_stock')),
            featured=bool(request.form.get('featured')),
            ingredients=request.form.get('ingredients', ''),
            weight=request.form.get('weight', ''),
        )
        db.session.add(product)
        db.session.flush()
        ingredient_ids = request.form.getlist('ingredient_ids')
        if ingredient_ids:
            product.linked_ingredients = Ingredient.query.filter(
                Ingredient.id.in_([int(i) for i in ingredient_ids])
            ).all()
        db.session.commit()
        cache.clear()
        flash(f'"{product.name}" added successfully!', 'success')
        return redirect(url_for('admin_products'))
    return render_template('admin/product_form.html', product=None, categories=categories,
                           all_ingredients=all_ingredients, faqs=[])


@app.route('/admin/products/edit/<int:pid>', methods=['GET', 'POST'])
@admin_required
def admin_edit_product(pid):
    product = Product.query.get_or_404(pid)
    categories = Category.query.order_by(Category.sort_order).all()
    all_ingredients = Ingredient.query.order_by(Ingredient.name).all()
    if request.method == 'POST':
        f = request.files.get('image')
        if f and f.filename:
            new_image = save_uploaded_image(f)
            if new_image:
                delete_uploaded_image(product.image)
                product.image = new_image
        orig = request.form.get('original_price', '').strip()
        product.name = request.form['name']
        product.short_description = request.form.get('short_description', '')
        product.description = request.form.get('description', '')
        product.price = float(request.form['price'])
        product.original_price = float(orig) if orig else None
        product.category_id = int(request.form['category_id'])
        product.in_stock = bool(request.form.get('in_stock'))
        product.featured = bool(request.form.get('featured'))
        product.ingredients = request.form.get('ingredients', '')
        product.weight = request.form.get('weight', '')
        ingredient_ids = request.form.getlist('ingredient_ids')
        product.linked_ingredients = Ingredient.query.filter(
            Ingredient.id.in_([int(i) for i in ingredient_ids])
        ).all() if ingredient_ids else []
        db.session.commit()
        cache.clear()
        flash(f'"{product.name}" updated successfully!', 'success')
        return redirect(url_for('admin_products'))
    faqs = ProductFAQ.query.filter_by(product_id=pid).order_by(ProductFAQ.sort_order).all()
    return render_template('admin/product_form.html', product=product, categories=categories,
                           all_ingredients=all_ingredients, faqs=faqs)


@app.route('/admin/products/delete/<int:pid>', methods=['POST'])
@admin_required
def admin_delete_product(pid):
    product = Product.query.get_or_404(pid)
    delete_uploaded_image(product.image)
    for img in product.images:
        delete_uploaded_image(img.image_url)
    name = product.name
    db.session.delete(product)
    db.session.commit()
    cache.clear()
    flash(f'"{name}" deleted.', 'success')
    return redirect(url_for('admin_products'))


@app.route('/admin/orders')
@admin_required
def admin_orders():
    status = request.args.get('status', '')
    query = Order.query
    if status:
        query = query.filter_by(status=status)
    orders = query.order_by(Order.created_at.desc()).all()
    return render_template('admin/orders.html', orders=orders, status=status)


@app.route('/admin/orders/<int:oid>')
@admin_required
def admin_order_detail(oid):
    order = Order.query.get_or_404(oid)
    items_subtotal = sum(item['price'] * item['qty'] for item in order.items)
    delivery_fee = order.total - items_subtotal
    return render_template('admin/order_detail.html', order=order,
                           items_subtotal=items_subtotal, delivery_fee=delivery_fee)


@app.route('/admin/orders/<int:oid>/edit', methods=['GET', 'POST'])
@admin_required
def admin_edit_order(oid):
    order = Order.query.get_or_404(oid)
    all_products = Product.query.filter_by(in_stock=True).order_by(Product.name).all()
    all_bundles = Bundle.query.filter_by(in_stock=True).order_by(Bundle.name).all()
    if request.method == 'POST':
        items_json = request.form.get('items_json', '[]')
        try:
            items = json.loads(items_json)
            if not items:
                flash('Order must have at least one item.', 'error')
                return redirect(url_for('admin_edit_order', oid=oid))
            order.items_json = items_json
            order.total = sum(i['price'] * i['qty'] for i in items) + float(request.form.get('delivery_fee', 0))
            order.customer_name = request.form.get('customer_name', order.customer_name)
            order.customer_phone = request.form.get('customer_phone', order.customer_phone)
            order.customer_email = request.form.get('customer_email', order.customer_email)
            order.address = request.form.get('address', order.address)
            order.city = request.form.get('city', order.city)
            order.notes = request.form.get('notes', order.notes)
            db.session.commit()
            flash('Order updated.', 'success')
            return redirect(url_for('admin_order_detail', oid=oid))
        except Exception as e:
            flash(f'Error updating order: {e}', 'error')
    items_subtotal = sum(i['price'] * i['qty'] for i in order.items)
    delivery_fee = order.total - items_subtotal
    product_options = [{'id': p.id, 'name': p.name, 'price': p.price, 'image': p.image, 'type': 'product'}
                       for p in all_products]
    bundle_options = [{'id': b.id, 'name': b.name, 'price': b.price, 'image': b.image, 'type': 'bundle'}
                      for b in all_bundles]
    return render_template('admin/order_edit.html', order=order,
                           items_subtotal=items_subtotal, delivery_fee=delivery_fee,
                           all_products=all_products, all_bundles=all_bundles,
                           product_options=product_options, bundle_options=bundle_options)


@app.route('/admin/orders/<int:oid>/status', methods=['POST'])
@admin_required
def admin_update_order_status(oid):
    order = Order.query.get_or_404(oid)
    order.status = request.form['status']
    db.session.commit()
    flash('Order status updated.', 'success')
    return redirect(request.referrer or url_for('admin_order_detail', oid=oid))


@app.route('/admin/orders/<int:oid>/delete', methods=['POST'])
@admin_required
def admin_delete_order(oid):
    order = Order.query.get_or_404(oid)
    db.session.delete(order)
    db.session.commit()
    flash(f'Order #{oid} deleted.', 'success')
    return redirect(url_for('admin_orders'))


@app.route('/admin/reviews')
@admin_required
def admin_reviews():
    reviews = Review.query.order_by(Review.created_at.desc()).all()
    return render_template('admin/reviews.html', reviews=reviews)


@app.route('/admin/reviews/<int:rid>/approve', methods=['POST'])
@admin_required
def admin_approve_review(rid):
    review = Review.query.get_or_404(rid)
    review.approved = not review.approved
    db.session.commit()
    flash('Review ' + ('approved.' if review.approved else 'hidden.'), 'success')
    return redirect(url_for('admin_reviews'))


@app.route('/admin/reviews/<int:rid>/delete', methods=['POST'])
@admin_required
def admin_delete_review(rid):
    review = Review.query.get_or_404(rid)
    db.session.delete(review)
    db.session.commit()
    flash('Review deleted.', 'success')
    return redirect(url_for('admin_reviews'))


@app.route('/admin/categories')
@admin_required
def admin_categories():
    categories = Category.query.order_by(Category.sort_order).all()
    return render_template('admin/categories.html', categories=categories)


@app.route('/admin/categories/add', methods=['POST'])
@admin_required
def admin_add_category():
    name = request.form['name'].strip()
    icon = request.form.get('icon', '🌿').strip()
    slug = name.lower().replace(' ', '-').replace('&', 'and')
    if not Category.query.filter_by(slug=slug).first():
        cat = Category(name=name, slug=slug, icon=icon,
                       sort_order=Category.query.count() + 1)
        db.session.add(cat)
        db.session.commit()
        cache.clear()
        flash(f'Category "{name}" added.', 'success')
    else:
        flash('Category already exists.', 'error')
    return redirect(url_for('admin_categories'))


@app.route('/admin/categories/delete/<int:cid>', methods=['POST'])
@admin_required
def admin_delete_category(cid):
    cat = Category.query.get_or_404(cid)
    if cat.products:
        flash('Cannot delete: category has products.', 'error')
    else:
        db.session.delete(cat)
        db.session.commit()
        cache.clear()
        flash(f'Category "{cat.name}" deleted.', 'success')
    return redirect(url_for('admin_categories'))


@app.route('/admin/bundles')
@admin_required
def admin_bundles():
    bundles = Bundle.query.order_by(Bundle.created_at.desc()).all()
    return render_template('admin/bundles.html', bundles=bundles)


def _products_data():
    products = Product.query.order_by(Product.name).all()
    return [{
        'id': p.id, 'name': p.name, 'price': p.price,
        'image': p.image, 'category': p.category.name, 'weight': p.weight,
    } for p in products]


def _parse_bundle_items(raw_json):
    try:
        raw_items = json.loads(raw_json or '[]')
    except (TypeError, ValueError):
        raw_items = []
    items = []
    for entry in raw_items:
        try:
            pid = int(entry['product_id'])
            qty = max(1, int(entry['qty']))
        except (KeyError, TypeError, ValueError):
            continue
        product = Product.query.get(pid)
        if product:
            items.append((product, qty))
    return items


@app.route('/admin/bundles/add', methods=['GET', 'POST'])
@admin_required
def admin_add_bundle():
    if request.method == 'POST':
        items = _parse_bundle_items(request.form.get('items_json'))
        if not items:
            flash('Select at least one product for the bundle.', 'error')
            return render_template('admin/bundle_form.html', bundle=None,
                                   products=_products_data(), selected_items=[])
        image_filename = save_uploaded_image(request.files.get('image'))
        original_price = sum(p.price * qty for p, qty in items)
        bundle = Bundle(
            name=request.form['name'],
            description=request.form.get('description', ''),
            price=float(request.form['price']),
            original_price=original_price,
            image=image_filename,
            in_stock=bool(request.form.get('in_stock')),
            featured=bool(request.form.get('featured')),
            is_deal=bool(request.form.get('is_deal')),
        )
        db.session.add(bundle)
        db.session.flush()
        for product, qty in items:
            db.session.add(BundleItem(bundle_id=bundle.id, product_id=product.id, quantity=qty))
        db.session.commit()
        cache.clear()
        flash(f'Bundle "{bundle.name}" created successfully!', 'success')
        return redirect(url_for('admin_bundles'))
    return render_template('admin/bundle_form.html', bundle=None,
                           products=_products_data(), selected_items=[])


@app.route('/admin/bundles/edit/<int:bid>', methods=['GET', 'POST'])
@admin_required
def admin_edit_bundle(bid):
    bundle = Bundle.query.get_or_404(bid)
    if request.method == 'POST':
        items = _parse_bundle_items(request.form.get('items_json'))
        if not items:
            flash('Select at least one product for the bundle.', 'error')
            selected_items = [{'product_id': bi.product_id, 'qty': bi.quantity} for bi in bundle.items]
            return render_template('admin/bundle_form.html', bundle=bundle,
                                   products=_products_data(), selected_items=selected_items)
        f = request.files.get('image')
        if f and f.filename:
            new_image = save_uploaded_image(f)
            if new_image:
                delete_uploaded_image(bundle.image)
                bundle.image = new_image
        bundle.name = request.form['name']
        bundle.description = request.form.get('description', '')
        bundle.price = float(request.form['price'])
        bundle.original_price = sum(p.price * qty for p, qty in items)
        bundle.in_stock = bool(request.form.get('in_stock'))
        bundle.featured = bool(request.form.get('featured'))
        bundle.is_deal = bool(request.form.get('is_deal'))
        BundleItem.query.filter_by(bundle_id=bundle.id).delete()
        for product, qty in items:
            db.session.add(BundleItem(bundle_id=bundle.id, product_id=product.id, quantity=qty))
        db.session.commit()
        cache.clear()
        flash(f'Bundle "{bundle.name}" updated successfully!', 'success')
        return redirect(url_for('admin_bundles'))
    selected_items = [{'product_id': bi.product_id, 'qty': bi.quantity} for bi in bundle.items]
    return render_template('admin/bundle_form.html', bundle=bundle,
                           products=_products_data(), selected_items=selected_items)


@app.route('/admin/bundles/delete/<int:bid>', methods=['POST'])
@admin_required
def admin_delete_bundle(bid):
    bundle = Bundle.query.get_or_404(bid)
    delete_uploaded_image(bundle.image)
    name = bundle.name
    db.session.delete(bundle)
    db.session.commit()
    cache.clear()
    flash(f'Bundle "{name}" deleted.', 'success')
    return redirect(url_for('admin_bundles'))


@app.route('/admin/settings', methods=['GET', 'POST'])
@admin_required
def admin_settings():
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'change_password':
            new_pw = request.form.get('new_password', '').strip()
            confirm_pw = request.form.get('confirm_password', '').strip()
            if not check_admin_password(request.form.get('current_password', '')):
                flash('Current password is wrong. Nothing was changed.', 'error')
            elif len(new_pw) < MIN_ADMIN_PASSWORD_LENGTH:
                flash(f'Password must be at least {MIN_ADMIN_PASSWORD_LENGTH} characters.', 'error')
            elif new_pw != confirm_pw:
                flash('Passwords do not match.', 'error')
            else:
                set_setting('admin_password_hash', generate_password_hash(new_pw))
                set_setting('admin_password_env_hash', generate_password_hash(ADMIN_PASSWORD))
                db.session.commit()
                flash('Password updated. Use the new password next time you log in.', 'success')
        elif action == 'upload_logo':
            f = request.files.get('logo')
            if f and f.filename:
                url = save_uploaded_image(f)
                if url:
                    set_setting('logo_url', url)
                    db.session.commit()
                    cache.clear()
                    flash('Logo updated successfully!', 'success')
                else:
                    flash('Upload failed. Check R2 storage is configured and the file is a valid image (PNG, JPG, WEBP).', 'error')
            else:
                flash('Please select an image file.', 'error')
    total_products = Product.query.count()
    total_orders = Order.query.count()
    total_categories = Category.query.count()
    db_label = 'PostgreSQL (Supabase)' if os.environ.get('DATABASE_URL') else 'SQLite (bohubrihi.db)'
    logo_url = image_url(get_setting('logo_url'))
    return render_template('admin/settings.html',
                           min_password_length=MIN_ADMIN_PASSWORD_LENGTH,
                           total_products=total_products,
                           total_orders=total_orders,
                           total_categories=total_categories,
                           db_label=db_label,
                           logo_url=logo_url)


# ─── Site Settings: General ───────────────────────────────────────────────────

@app.route('/admin/site-settings/general', methods=['GET', 'POST'])
@admin_required
def admin_site_settings_general():
    if request.method == 'POST':
        for key in SETTING_KEYS:
            if key == 'announcement_active':
                value = '1' if request.form.get(key) else '0'
            elif key in ('hero_image_url', 'hero_image_url_2', 'hero_image_url_3'):
                suffix = key[len('hero_image_url'):]
                f = request.files.get('hero_image_file' + suffix)
                if f and f.filename:
                    uploaded = save_uploaded_image(f)
                    value = uploaded if uploaded else request.form.get(key, '').strip()
                else:
                    value = request.form.get(key, '').strip()
            else:
                value = request.form.get(key, '').strip()
            set_setting(key, value)
        db.session.commit()
        cache.clear()
        flash('Site settings saved.', 'success')
        return redirect(url_for('admin_site_settings_general'))
    settings = {key: get_setting(key) for key in SETTING_KEYS}
    return render_template('admin/site_settings_general.html', settings=settings)


# ─── Testimonials ─────────────────────────────────────────────────────────────

@app.route('/admin/testimonials')
@admin_required
def admin_testimonials():
    items = Testimonial.query.order_by(Testimonial.created_at.desc()).all()
    return render_template('admin/testimonials.html', items=items)


@app.route('/admin/testimonials/add', methods=['GET', 'POST'])
@admin_required
def admin_add_testimonial():
    if request.method == 'POST':
        photo = save_uploaded_image(request.files.get('customer_photo'))
        try:
            rating = max(1, min(5, int(request.form.get('star_rating', 5))))
        except ValueError:
            rating = 5
        t = Testimonial(
            customer_name=request.form['customer_name'].strip(),
            customer_photo=photo,
            review_text=request.form.get('review_text', '').strip(),
            star_rating=rating,
            active=bool(request.form.get('active')),
        )
        db.session.add(t)
        db.session.commit()
        flash('Testimonial added.', 'success')
        return redirect(url_for('admin_testimonials'))
    return render_template('admin/testimonial_form.html', item=None)


@app.route('/admin/testimonials/edit/<int:tid>', methods=['GET', 'POST'])
@admin_required
def admin_edit_testimonial(tid):
    t = Testimonial.query.get_or_404(tid)
    if request.method == 'POST':
        f = request.files.get('customer_photo')
        if f and f.filename:
            new_photo = save_uploaded_image(f)
            if new_photo:
                delete_uploaded_image(t.customer_photo)
                t.customer_photo = new_photo
        try:
            rating = max(1, min(5, int(request.form.get('star_rating', 5))))
        except ValueError:
            rating = 5
        t.customer_name = request.form['customer_name'].strip()
        t.review_text   = request.form.get('review_text', '').strip()
        t.star_rating   = rating
        t.active        = bool(request.form.get('active'))
        db.session.commit()
        flash('Testimonial updated.', 'success')
        return redirect(url_for('admin_testimonials'))
    return render_template('admin/testimonial_form.html', item=t)


@app.route('/admin/testimonials/delete/<int:tid>', methods=['POST'])
@admin_required
def admin_delete_testimonial(tid):
    t = Testimonial.query.get_or_404(tid)
    delete_uploaded_image(t.customer_photo)
    db.session.delete(t)
    db.session.commit()
    flash('Testimonial deleted.', 'success')
    return redirect(url_for('admin_testimonials'))


# ─── Before & After ───────────────────────────────────────────────────────────

@app.route('/admin/before-after')
@admin_required
def admin_before_after():
    items = BeforeAfter.query.order_by(BeforeAfter.created_at.desc()).all()
    return render_template('admin/before_after.html', items=items)


@app.route('/admin/before-after/add', methods=['GET', 'POST'])
@admin_required
def admin_add_before_after():
    if request.method == 'POST':
        before_img = save_uploaded_image(request.files.get('before_image'))
        after_img  = save_uploaded_image(request.files.get('after_image'))
        ba = BeforeAfter(
            before_image=before_img,
            after_image=after_img,
            caption=request.form.get('caption', '').strip(),
            active=bool(request.form.get('active')),
        )
        db.session.add(ba)
        db.session.commit()
        flash('Before & After entry added.', 'success')
        return redirect(url_for('admin_before_after'))
    return render_template('admin/before_after_form.html', item=None)


@app.route('/admin/before-after/edit/<int:bid>', methods=['GET', 'POST'])
@admin_required
def admin_edit_before_after(bid):
    ba = BeforeAfter.query.get_or_404(bid)
    if request.method == 'POST':
        f_b = request.files.get('before_image')
        if f_b and f_b.filename:
            new_img = save_uploaded_image(f_b)
            if new_img:
                delete_uploaded_image(ba.before_image)
                ba.before_image = new_img
        f_a = request.files.get('after_image')
        if f_a and f_a.filename:
            new_img = save_uploaded_image(f_a)
            if new_img:
                delete_uploaded_image(ba.after_image)
                ba.after_image = new_img
        ba.caption = request.form.get('caption', '').strip()
        ba.active  = bool(request.form.get('active'))
        db.session.commit()
        flash('Before & After entry updated.', 'success')
        return redirect(url_for('admin_before_after'))
    return render_template('admin/before_after_form.html', item=ba)


@app.route('/admin/before-after/delete/<int:bid>', methods=['POST'])
@admin_required
def admin_delete_before_after(bid):
    ba = BeforeAfter.query.get_or_404(bid)
    delete_uploaded_image(ba.before_image)
    delete_uploaded_image(ba.after_image)
    db.session.delete(ba)
    db.session.commit()
    flash('Before & After entry deleted.', 'success')
    return redirect(url_for('admin_before_after'))


# ─── Blog ─────────────────────────────────────────────────────────────────────

@app.route('/admin/blog')
@admin_required
def admin_blog():
    posts = BlogPost.query.order_by(BlogPost.created_at.desc()).all()
    return render_template('admin/blog.html', posts=posts)


@app.route('/admin/blog/add', methods=['GET', 'POST'])
@admin_required
def admin_add_blog_post():
    if request.method == 'POST':
        title = request.form['title'].strip()
        cover = save_uploaded_image(request.files.get('cover_image'))
        post  = BlogPost(
            title=title,
            slug=_unique_blog_slug(title),
            cover_image=cover,
            body=request.form.get('body', ''),
            published=bool(request.form.get('published')),
        )
        db.session.add(post)
        db.session.commit()
        flash(f'"{post.title}" saved.', 'success')
        return redirect(url_for('admin_blog'))
    return render_template('admin/blog_form.html', post=None)


@app.route('/admin/blog/edit/<int:post_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_blog_post(post_id):
    post = BlogPost.query.get_or_404(post_id)
    if request.method == 'POST':
        f = request.files.get('cover_image')
        if f and f.filename:
            new_img = save_uploaded_image(f)
            if new_img:
                delete_uploaded_image(post.cover_image)
                post.cover_image = new_img
        title = request.form['title'].strip()
        if title != post.title:
            post.slug = _unique_blog_slug(title, exclude_id=post.id)
        post.title     = title
        post.body      = request.form.get('body', '')
        post.published = bool(request.form.get('published'))
        db.session.commit()
        flash(f'"{post.title}" updated.', 'success')
        return redirect(url_for('admin_blog'))
    return render_template('admin/blog_form.html', post=post)


@app.route('/admin/blog/delete/<int:post_id>', methods=['POST'])
@admin_required
def admin_delete_blog_post(post_id):
    post = BlogPost.query.get_or_404(post_id)
    delete_uploaded_image(post.cover_image)
    title = post.title
    db.session.delete(post)
    db.session.commit()
    flash(f'"{title}" deleted.', 'success')
    return redirect(url_for('admin_blog'))


@app.route('/admin/blog/<int:post_id>/toggle', methods=['POST'])
@admin_required
def admin_toggle_blog_post(post_id):
    post = BlogPost.query.get_or_404(post_id)
    post.published = not post.published
    db.session.commit()
    flash(f'"{post.title}" {"published" if post.published else "unpublished"}.', 'success')
    return redirect(url_for('admin_blog'))


# ─── Pages ────────────────────────────────────────────────────────────────────

@app.route('/admin/pages')
@admin_required
def admin_pages():
    pages = {p.slug: p for p in Page.query.all()}
    return render_template('admin/pages.html', pages=pages, page_slugs=PAGE_SLUGS)


@app.route('/admin/pages/<slug>', methods=['GET', 'POST'])
@admin_required
def admin_edit_page(slug):
    page = Page.query.get_or_404(slug)
    if request.method == 'POST':
        page.title      = request.form['title'].strip()
        page.body       = request.form.get('body', '')
        page.updated_at = datetime.utcnow()
        db.session.commit()
        flash(f'"{page.title}" updated.', 'success')
        return redirect(url_for('admin_pages'))
    return render_template('admin/page_form.html', page=page)


# ─── Ingredients ──────────────────────────────────────────────────────────────

@app.route('/admin/ingredients')
@admin_required
def admin_ingredients():
    items = Ingredient.query.order_by(Ingredient.name).all()
    return render_template('admin/ingredients.html', items=items)


@app.route('/admin/ingredients/add', methods=['GET', 'POST'])
@admin_required
def admin_add_ingredient():
    if request.method == 'POST':
        img = save_uploaded_image(request.files.get('image'))
        ing = Ingredient(
            name=request.form['name'].strip(),
            description=request.form.get('description', '').strip(),
            benefits=request.form.get('benefits', '').strip(),
            source=request.form.get('source', '').strip(),
            image=img,
        )
        db.session.add(ing)
        db.session.commit()
        flash(f'"{ing.name}" added.', 'success')
        return redirect(url_for('admin_ingredients'))
    return render_template('admin/ingredient_form.html', item=None)


@app.route('/admin/ingredients/edit/<int:iid>', methods=['GET', 'POST'])
@admin_required
def admin_edit_ingredient(iid):
    ing = Ingredient.query.get_or_404(iid)
    if request.method == 'POST':
        f = request.files.get('image')
        if f and f.filename:
            new_img = save_uploaded_image(f)
            if new_img:
                delete_uploaded_image(ing.image)
                ing.image = new_img
        ing.name        = request.form['name'].strip()
        ing.description = request.form.get('description', '').strip()
        ing.benefits    = request.form.get('benefits', '').strip()
        ing.source      = request.form.get('source', '').strip()
        db.session.commit()
        flash(f'"{ing.name}" updated.', 'success')
        return redirect(url_for('admin_ingredients'))
    return render_template('admin/ingredient_form.html', item=ing)


@app.route('/admin/ingredients/delete/<int:iid>', methods=['POST'])
@admin_required
def admin_delete_ingredient(iid):
    ing = Ingredient.query.get_or_404(iid)
    delete_uploaded_image(ing.image)
    name = ing.name
    db.session.delete(ing)
    db.session.commit()
    flash(f'"{name}" deleted.', 'success')
    return redirect(url_for('admin_ingredients'))


def _seed_product_faqs():
    DEFAULT_FAQS = [
        ("Is this product safe for sensitive skin?",
         "Yes, all Bohubrihi products are made with natural ingredients and are free from harsh chemicals."),
        ("How long will delivery take?",
         "We deliver within 2-5 working days across Bangladesh via cash on delivery."),
        ("What is your return policy?",
         "We accept returns within 7 days if the product is unused and in original packaging."),
    ]
    products = Product.query.all()
    changed = False
    for product in products:
        if ProductFAQ.query.filter_by(product_id=product.id).count() == 0:
            for i, (q, a) in enumerate(DEFAULT_FAQS):
                db.session.add(ProductFAQ(product_id=product.id, question=q, answer=a, sort_order=i))
            changed = True
    if changed:
        db.session.commit()


# ─── Product FAQs ─────────────────────────────────────────────────────────────

@app.route('/admin/products/<int:pid>/faqs/add', methods=['POST'])
@admin_required
def admin_add_product_faq(pid):
    Product.query.get_or_404(pid)
    q = request.form.get('question', '').strip()
    a = request.form.get('answer', '').strip()
    if q and a:
        count = ProductFAQ.query.filter_by(product_id=pid).count()
        faq = ProductFAQ(product_id=pid, question=q, answer=a, sort_order=count)
        db.session.add(faq)
        db.session.commit()
        cache.clear()
        flash('FAQ added.', 'success')
    else:
        flash('Question and answer are both required.', 'error')
    return redirect(url_for('admin_edit_product', pid=pid))


@app.route('/admin/products/<int:pid>/faqs/<int:fid>/delete', methods=['POST'])
@admin_required
def admin_delete_product_faq(pid, fid):
    faq = ProductFAQ.query.filter_by(id=fid, product_id=pid).first_or_404()
    db.session.delete(faq)
    db.session.commit()
    cache.clear()
    flash('FAQ deleted.', 'success')
    return redirect(url_for('admin_edit_product', pid=pid))


@app.route('/admin/products/<int:pid>/variants/add', methods=['POST'])
@admin_required
def admin_add_product_variant(pid):
    Product.query.get_or_404(pid)
    label = request.form.get('label', '').strip()
    try:
        price = float(request.form.get('price', 0))
    except (ValueError, TypeError):
        price = 0.0
    orig_raw = request.form.get('original_price', '').strip()
    original_price = float(orig_raw) if orig_raw else None
    in_stock = bool(request.form.get('in_stock'))
    count = ProductVariant.query.filter_by(product_id=pid).count()
    v = ProductVariant(product_id=pid, label=label, price=price,
                       original_price=original_price, in_stock=in_stock, sort_order=count)
    db.session.add(v)
    db.session.commit()
    cache.clear()
    flash('Variant added.', 'success')
    return redirect(url_for('admin_edit_product', pid=pid))


@app.route('/admin/products/<int:pid>/variants/<int:vid>/delete', methods=['POST'])
@admin_required
def admin_delete_product_variant(pid, vid):
    v = ProductVariant.query.filter_by(id=vid, product_id=pid).first_or_404()
    db.session.delete(v)
    db.session.commit()
    cache.clear()
    flash('Variant deleted.', 'success')
    return redirect(url_for('admin_edit_product', pid=pid))


@app.route('/admin/products/<int:pid>/images/upload', methods=['POST'])
@admin_required
def admin_upload_product_image(pid):
    product = Product.query.get_or_404(pid)
    count = ProductImage.query.filter_by(product_id=pid).count()
    if count >= 8:
        return jsonify({'success': False, 'error': 'Maximum 8 images per product'})
    f = request.files.get('image')
    url = save_uploaded_image(f)
    if not url:
        return jsonify({'success': False, 'error': 'Upload failed — check R2 configuration'})
    is_primary = count == 0
    img = ProductImage(product_id=pid, image_url=url, sort_order=count, is_primary=is_primary)
    db.session.add(img)
    if is_primary:
        product.image = url
    db.session.commit()
    cache.clear()
    return jsonify({'success': True, 'image': {
        'id': img.id, 'image_url': img.image_url,
        'is_primary': img.is_primary, 'sort_order': img.sort_order,
    }})


@app.route('/admin/products/<int:pid>/images/<int:iid>/delete', methods=['POST'])
@admin_required
def admin_delete_product_image(pid, iid):
    img = ProductImage.query.filter_by(id=iid, product_id=pid).first_or_404()
    was_primary = img.is_primary
    delete_uploaded_image(img.image_url)
    db.session.delete(img)
    db.session.commit()
    if was_primary:
        first = ProductImage.query.filter_by(product_id=pid).order_by(ProductImage.sort_order).first()
        if first:
            first.is_primary = True
            product = Product.query.get(pid)
            if product:
                product.image = first.image_url
            db.session.commit()
    cache.clear()
    return jsonify({'success': True})


@app.route('/admin/products/<int:pid>/images/<int:iid>/primary', methods=['POST'])
@admin_required
def admin_set_primary_product_image(pid, iid):
    ProductImage.query.filter_by(product_id=pid).update({'is_primary': False})
    img = ProductImage.query.filter_by(id=iid, product_id=pid).first_or_404()
    img.is_primary = True
    product = Product.query.get(pid)
    if product:
        product.image = img.image_url
    db.session.commit()
    cache.clear()
    return jsonify({'success': True})


@app.route('/admin/products/<int:pid>/images/reorder', methods=['POST'])
@admin_required
def admin_reorder_product_images(pid):
    data = request.get_json() or []
    for item in data:
        img = ProductImage.query.filter_by(id=item.get('id'), product_id=pid).first()
        if img:
            img.sort_order = item.get('sort_order', 0)
    db.session.commit()
    cache.clear()
    return jsonify({'success': True})


with app.app_context():
    db.create_all()
    with db.engine.connect() as conn:
        for stmt in [
            'ALTER TABLE product ADD COLUMN short_description TEXT',
            'ALTER TABLE "order" ADD COLUMN user_id INTEGER',
        ]:
            try:
                conn.execute(db.text(stmt))
                conn.commit()
            except Exception:
                conn.rollback()
    seed_data()
    _seed_pages()
    _seed_product_faqs()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
