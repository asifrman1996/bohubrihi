from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, make_response, g, abort, has_app_context, has_request_context
from flask_sqlalchemy import SQLAlchemy
from flask_caching import Cache
from sqlalchemy.orm import defer, selectinload
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
from types import SimpleNamespace
import os, re, json, math, hashlib, hmac, secrets, sys, smtplib, threading, time
from html import escape
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import admin
import insights
import offers
import posts as guides
import product_text
import questions
import slack_status
import ready
import seo
import site_text
import storefront
from dotenv import load_dotenv
load_dotenv()

try:
    from slack_sdk import WebClient as SlackClient
    from slack_sdk.errors import SlackApiError
except ImportError:
    SlackClient = None
    SlackApiError = Exception

app = Flask(__name__)
app.wsgi_app = seo.EnglishAddresses(app.wsgi_app)

_flask_url_for = url_for


def url_for(endpoint, **values):
    """Pictures and scripts have one address, also on the /en pages."""
    url = _flask_url_for(endpoint, **values)
    return url.removeprefix('/en') if endpoint == 'static' else url


app.jinja_env.globals['url_for'] = url_for
_db_url = os.environ.get('DATABASE_URL', 'sqlite:///bohubrihi.db')
if _db_url.startswith('postgres://'):
    _db_url = _db_url.replace('postgres://', 'postgresql://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = _db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
if _db_url.startswith('postgresql://'):
    # The Supabase session pooler recycles idle connections; pre_ping
    # detects a dropped connection and reconnects instead of raising.
    # It accepts 15 connections in all, also while a new version starts beside the old one. So one server
    # uses at most 6 (4 visitors and 2 for background work); anything more waits a moment instead of failing.
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True, 'pool_size': 4, 'max_overflow': 2, 'pool_timeout': 25}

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
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 7 * 24 * 3600  # CSS/JS links carry a version, see inject_version

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', '').strip()
MIN_ADMIN_PASSWORD_LENGTH = 12

db = SQLAlchemy(app)
cache = Cache(app, config={'CACHE_TYPE': 'SimpleCache', 'CACHE_DEFAULT_TIMEOUT': 60, 'CACHE_THRESHOLD': 2000})


def _asset_version():
    """Changes only when a CSS or JS file changes, so browsers can keep their copy."""
    digest = hashlib.sha256()
    for folder in ('css', 'js'):
        for name in sorted(os.listdir(os.path.join(app.static_folder, folder))):
            with open(os.path.join(app.static_folder, folder, name), 'rb') as f:
                digest.update(f.read())
    return digest.hexdigest()[:10]


ASSET_VERSION = _asset_version()

# Charges until the admin sets others (Admin > Website > Delivery charges). In taka, except the last.
CHARGES = {'fee_dhaka': 70, 'fee_sub-urban': 110, 'fee_outside': 130,
           'fee_kg': 20,        # for each kg, or part of one, after the first
           'cod_percent': 1}    # of everything the courier collects, rounded up


def charge(key):
    try:
        value = float(get_setting(key, ''))
    except ValueError:
        return CHARGES[key]
    return int(value) if value == int(value) else value


def delivery_fees():
    return {area: charge(f'fee_{area}') for area in ('dhaka', 'sub-urban', 'outside')}


def json_setting(key, default):
    """A setting that holds a list or a dict. Read once for each visit."""
    parsed = g.setdefault('json_settings', {})
    if key not in parsed:
        try:
            parsed[key] = json.loads(get_setting(key) or 'null')
        except ValueError:
            parsed[key] = None
    return default if parsed[key] is None else parsed[key]


def sold_out_ids():
    """Products that are out of stock: still on the website, but nobody can order them. in_stock means "shown on the website"."""
    return set(json_setting('sold_out', []))


# What the admin wrote about products: storefront.py asks for it.
storefront.own = lambda: json_setting('product_own', {}) if has_app_context() else {}
storefront.renamed = lambda: json_setting('product_renamed', {}) if has_app_context() else {}


def visitor_lang():
    """'bn' or 'en': an /en address, then what the visitor picked, then the language of their phone or browser."""
    if 'lang' not in g:
        g.lang = 'en' if request.script_root == '/en' else request.cookies.get('bbLang')
        if g.lang not in ('bn', 'en'):
            wanted = [code.lower()[:2] for code, _ in request.accept_languages]
            g.lang = next((code for code in wanted if code in ('bn', 'en')), 'bn')
    return g.lang


def T(bn, en):
    """The same text in the visitor's language."""
    return en if visitor_lang() == 'en' else bn


def _page_key(params):
    lang = visitor_lang()
    return '|'.join(['page', offers.stamp(), lang, request.script_root, request.path] + [request.args.get(p, '') for p in params]), lang


copies = ready.Ready(app, cache, _page_key)
cached_page = copies.page


@app.after_request
def show_admin_changes(response):
    """Whatever the admin saved is on the site at once. Orders don't change any page."""
    if (request.method == 'POST' and response.status_code < 400 and session.get('admin_logged_in')
            and request.path.startswith('/admin/') and not request.path.startswith(('/admin/orders', '/admin/log', '/admin/upload'))):
        copies.clear()
    return response


@app.before_request
def one_address():
    """Render also serves the shop on its own onrender.com address. Google must only see one shop."""
    # Render's own health check also comes to that address, and gets its normal answer.
    if (request.host.endswith('.onrender.com') and request.method in ('GET', 'HEAD')
            and not (request.user_agent.string or '').startswith('Render')):
        return redirect(seo.SITE + request.script_root + request.full_path.rstrip('?'), 301)


@app.after_request
def safe_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    if IS_PRODUCTION:
        response.headers['Strict-Transport-Security'] = 'max-age=31536000'
    if request.path.startswith('/admin') or request.endpoint in ('order_success', 'store_account'):
        response.headers['Cache-Control'] = 'no-store'  # names and phone numbers
    elif request.endpoint == 'static' and response.status_code == 200 and (
            request.args.get('v') == ASSET_VERSION or request.path.startswith('/static/fonts/')):  # fonts have their version in the name
        response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
    return response


_tries, _tries_lock = {}, threading.Lock()


def too_many(what, limit, minutes, add=True):
    """True once this visitor has done something more than limit times within that many minutes."""
    who = (what, request.headers.get('CF-Connecting-IP') or request.remote_addr)
    now = time.time()
    with _tries_lock:
        if len(_tries) > 5000:
            _tries.clear()
        recent = [t for t in _tries.get(who, []) if now - t < minutes * 60]
        if add and len(recent) < limit:
            _tries[who] = recent + [now]
        return len(recent) >= limit


@app.after_request
def vary_by_language(response):
    if response.mimetype == 'text/html':
        response.vary.update(['Accept-Language', 'Cookie'])
    return response


@app.context_processor
def inject_language():
    lang = visitor_lang()
    return dict(lang=lang, T=T,
                local=lambda text: site_text.local(text, lang),
                show_name=lambda name: storefront.show_name(name, lang),
                cat_name=lambda cat: T(category_bn(cat), cat.name))


def category_bn(cat):
    """The Bangla name typed in the admin, else the built-in one."""
    return json_setting('category_bn', {}).get(cat.slug) or storefront.CATEGORY_BN.get(cat.slug, cat.name)


@app.context_processor
def inject_storefront():
    return dict(storefront=storefront, customer_posts=customer_posts, delivery_fees=delivery_fees(), weight_fee=charge('fee_kg'), cod_percent=charge('cod_percent'))


@app.context_processor
def inject_version():
    return dict(cache_bust=ASSET_VERSION)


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
        full = filled_sections()
        cats = full['menu']
    except Exception:
        full, cats = {}, []
    return dict(nav_categories=cats, has_sets=full.get('sets'), has_blog=full.get('blog'))


def filled_sections():
    """Which parts of the shop have something in them. Menus never link to an empty page."""
    return copies.data('filled_sections', _filled_sections)


def _filled_sections():
    filled = {c for c, in db.session.query(Product.category_id).filter_by(in_stock=True).distinct()}
    return dict(categories=filled,
                menu=[SimpleNamespace(id=c.id, name=c.name, slug=c.slug, icon=c.icon)
                      for c in Category.query.order_by(Category.sort_order).all() if c.id in filled],
                sets=Bundle.query.filter_by(in_stock=True).count() > 0,
                blog=BlogPost.query.filter_by(published=True).count() > 0)


@app.context_processor
def inject_seo():
    path = request.path
    # An English visitor on a Bangla address still sees that address, so it names itself, not the /en one.
    here = 'en' if request.script_root == '/en' else 'bn'
    return dict(seo=seo, address_lang=here, page_address=lambda lang, query='': seo.address(path, lang, query))


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    slug = db.Column(db.String(100), nullable=False, unique=True)
    icon = db.Column(db.String(10), default='🌿')
    sort_order = db.Column(db.Integer, default=0)
    products = db.relationship('Product', backref='category', lazy=True)


class CatalogBackup(db.Model):
    """The shop's products, prices, sets, pages and settings as they were before a catalog update."""
    __tablename__ = 'catalog_backups'
    name = db.Column(db.String(60), primary_key=True)
    made_at = db.Column(db.DateTime, default=datetime.utcnow)
    data = db.Column(db.Text, nullable=False)
    changes = db.Column(db.Text, default='')


product_ingredients = db.Table('product_ingredients',
    db.Column('product_id',   db.Integer, db.ForeignKey('product.id'),     primary_key=True),
    db.Column('ingredient_id', db.Integer, db.ForeignKey('ingredients.id'), primary_key=True),
)


class Product(offers.Priced, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    short_description = db.Column(db.Text, default='')
    description = db.Column(db.Text, default='')
    full_price = db.Column('price', db.Float, nullable=False)          # price is this one, or less during a sale
    old_price = db.Column('original_price', db.Float, nullable=True)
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

    @property
    def sold_out(self):
        return self.id in sold_out_ids()


class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    customer_name = db.Column(db.String(100), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, default='')
    approved = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Bundle(offers.PricedSet, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default='')
    full_price = db.Column('price', db.Float, nullable=False)
    old_price = db.Column('original_price', db.Float, nullable=False, default=0)
    image = db.Column(db.String(300), default='')
    in_stock = db.Column(db.Boolean, default=True)
    featured = db.Column(db.Boolean, default=False)
    is_deal = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('BundleItem', backref='bundle', lazy=True, cascade='all, delete-orphan')

    @property
    def sold_out(self):
        """A set cannot be sent while one of its products is out of stock."""
        return any(i.product_id in sold_out_ids() for i in self.items)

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
    coupon = db.Column(db.String(40), default='')
    discount = db.Column(db.Float, default=0)      # already taken off the total

    @property
    def items(self):
        return json.loads(self.items_json)

    @property
    def goods(self):
        """The products alone, before the discount."""
        return sum(i['price'] * i['qty'] for i in self.items)

    @property
    def charges(self):
        """Delivery, weight and cash on delivery."""
        return self.total - self.goods + (self.discount or 0)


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


class ProductVariant(offers.Priced, db.Model):
    __tablename__ = 'product_variants'
    id             = db.Column(db.Integer, primary_key=True)
    product_id     = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    label          = db.Column(db.String(100), nullable=False)
    full_price     = db.Column('price', db.Float, nullable=False)
    old_price      = db.Column('original_price', db.Float, nullable=True)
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


def after_order(order, items):
    """Tell the team and the customer in the background, so the customer doesn't wait for Slack."""
    send = [notify_slack_order(order, items), send_order_confirmation_email(order, items)]
    # Not a daemon: a server that is restarting finishes these first.
    threading.Thread(target=lambda: [job() for job in send if job]).start()


def notify_slack_order(order, items):
    """Writes the message now and returns the function that sends it."""
    if not SlackClient:
        print("Slack: slack_sdk not installed", file=sys.stderr)
        return
    if not SLACK_BOT_TOKEN:
        print("Slack: SLACK_BOT_TOKEN env var not set", file=sys.stderr)
        return
    def safe(text):  # Slack reads <!channel> and the like as commands
        return str(text or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    try:
        total_qty = sum(i['qty'] for i in items)
        lines = []
        for idx, item in enumerate(items, 1):
            weight = ""
            if item.get('type') != 'bundle':
                p = None if ' – ' in item['name'] else db.session.get(Product, item['id'])  # a chosen size is in the name
                weight = f" {p.weight}" if p and p.weight else ""
            else:
                weight = " (Bundle)"
            lines.append(f"{idx}.{item['name'].strip()}{weight} - {item['qty']} pcs")
        text = (
            f"#{order.id}\n\n"
            f"Amount due (COD): {order.total:.0f}tk\n\n"
            f"Name: {safe(order.customer_name)}\n\n"
            f"Number: {order.customer_phone}\n\n"
            f"Address:\n"
            f"Area: {safe(order.address)}\n"
            f"District: {safe(order.city)}\n\n"
            f"Product list:\n"
            + "\n".join(lines) +
            f"\n\nTotal Products: {total_qty} pcs"
            + (f"\n\nCoupon: {order.coupon} (-{order.discount:.0f}tk, already taken off)" if order.discount else "")
            + (f"\n\nNote from customer: {safe(order.notes)}" if order.notes else "")
        )
    except Exception as e:
        print(f"Slack error for order #{order.id}: {e}", file=sys.stderr)
        return
    oid = order.id

    def send():
        for wait in (0, 5, 20):
            time.sleep(wait)
            try:
                SlackClient(token=SLACK_BOT_TOKEN, timeout=15).chat_postMessage(channel=SLACK_CHANNEL, text=text)
                print(f"Slack: order #{oid} notification sent", file=sys.stderr)
                return
            except Exception as e:
                print(f"Slack error for order #{oid}: {e}", file=sys.stderr)
    return send


def send_order_confirmation_email(order, items):
    if not order.customer_email:
        return
    if not (SMTP_HOST and SMTP_PORT and SMTP_USER and SMTP_PASSWORD and SMTP_FROM):
        print("Email: SMTP env vars not fully configured, skipping confirmation email", file=sys.stderr)
        return
    try:
        rows = "".join(
            f"<tr>"
            f"<td style='padding:8px 12px; border-bottom:1px solid #e2e8f0;'>{escape(item['name'])}</td>"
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
            <h2 style="font-size:1.15rem; margin-top:0;">Thank you, {escape(order.customer_name)}!</h2>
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
                {f"<tr><td colspan='2' style='padding:8px 12px; text-align:right;'>Coupon {escape(order.coupon)}</td><td style='padding:8px 12px; text-align:right;'>-৳{order.discount:.0f}</td></tr>" if order.discount else ''}
                <tr>
                  <td colspan="2" style="padding:10px 12px; text-align:right; font-weight:700;">Amount Due (COD)</td>
                  <td style="padding:10px 12px; text-align:right; font-weight:700; color:#134e4a;">৳{order.total:.0f}</td>
                </tr>
              </tfoot>
            </table>
            <h3 style="font-size:1rem; margin-bottom:6px;">Delivery Address</h3>
            <p style="margin:0; color:#475569;">{escape(order.address)}<br>{escape(order.city)}<br>{order.customer_phone}</p>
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
    except Exception as e:
        print(f"Email error for order #{order.id}: {e}", file=sys.stderr)
        return
    oid, to = order.id, order.customer_email

    def send():
        port = int(SMTP_PORT)
        try:
            with (smtplib.SMTP_SSL if port == 465 else smtplib.SMTP)(SMTP_HOST, port, timeout=20) as server:
                if port != 465:
                    server.starttls()
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.sendmail(SMTP_FROM, [to], msg.as_string())
            print(f"Email: confirmation sent for order #{oid}", file=sys.stderr)
        except Exception as e:
            print(f"Email error for order #{oid}: {e}", file=sys.stderr)
    return send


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


@app.template_filter()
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
    # Catalogue pictures in static/uploads/products/ have a small copy in products/sm/.
    # R2 has no built-in resize transform, so uploaded images are served full size.
    if image and image.startswith('products/') and width and width <= 440:
        return image_url(image.replace('products/', 'products/sm/', 1))
    return image_url(image)


def check_password(user, pw):
    """Accounts made before December 2026 have an older, weaker hash. It is replaced at the next login."""
    if re.fullmatch(r'[0-9a-f]{64}', user.password_hash):
        if not hmac.compare_digest(hashlib.sha256(pw.encode()).hexdigest(), user.password_hash):
            return False
        user.password_hash = generate_password_hash(pw)
        db.session.commit()
        return True
    return check_password_hash(user.password_hash, pw)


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


PAGE_SLUGS = [
    ('faq',      'FAQ'),
    ('shipping', 'Shipping Policy'),
    ('returns',  'Returns Policy'),
    ('about',    'About Us'),
    ('privacy',  'Privacy and Cookies'),
]


def get_all_settings():
    if 'site_settings' not in g:
        in_admin = has_request_context() and request.path.startswith('/admin')
        g.site_settings = _read_settings() if in_admin else copies.data('site_settings', _read_settings)
    return g.site_settings


def _read_settings():
    return {s.key: s.value for s in SiteSetting.query.all()}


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

OLD_CATEGORIES = {'creams': '/shop?category=face-care', 'gift-sets': '/sets'}


LONG_TEXTS = (Product.description, Product.ingredients)


def _with_card_data(query):
    """Load what a product card needs in a fixed number of queries, not a few per product. The long texts stay
    behind: they were nine tenths of what the shop read from the database, which has a monthly limit."""
    return query.options(selectinload(Product.category), selectinload(Product.variants), *map(defer, LONG_TEXTS))


def _with_bundle_items(query):
    product = selectinload(Bundle.items).selectinload(BundleItem.product)
    return query.options(product.selectinload(Product.category), product.options(*map(defer, LONG_TEXTS)))


@app.route('/')
@cached_page()
def index():
    products = [p for p in _with_card_data(Product.query).filter_by(in_stock=True).all() if not p.sold_out]
    featured = best_sellers(products)
    bundles = [b for b in _with_bundle_items(Bundle.query).filter_by(featured=True, in_stock=True).order_by(Bundle.id).all() if not b.sold_out]
    testimonials = Testimonial.query.filter_by(active=True).order_by(Testimonial.created_at.desc()).all()
    hero = top_products(products)
    return render_template('store/index.html',
                           featured=featured[:8], hero=hero,
                           featured_bundles=bundles,
                           testimonials=testimonials, posts=newest_posts(3))


@app.route('/shop')
@cached_page('category', 'concern', 'q')
def shop():
    # Every product is sent once; store.js filters them on the page without a reload.
    # The filter in the URL is applied here too, so links work before the script runs.
    categories = Category.query.order_by(Category.sort_order).all()
    active_cat = next((c for c in categories if c.slug == request.args.get('category')), None)
    if request.args.get('category') and (not active_cat or active_cat.id not in filled_sections()['categories']):
        # Categories the shop used to have. Facebook and Google still link to them.
        old = OLD_CATEGORIES.get(request.args['category'])
        return redirect(request.script_root + (old or '/shop'), 301 if old else 302)
    concern = next((c for c in storefront.CONCERNS if c['slug'] == request.args.get('concern')), None)
    search = request.args.get('q', '').strip()
    products = _with_card_data(Product.query).filter_by(in_stock=True).all()
    order = {k: i for i, k in enumerate(storefront.BY_KEY)}
    # Best sellers first, products still waiting for a photo and those out of stock last.
    products.sort(key=lambda p: (p.sold_out, not p.image, not p.featured, order.get(storefront.key(p.name), len(order)), -p.id))
    bundles = _with_bundle_items(Bundle.query).filter_by(in_stock=True).order_by(Bundle.id).all()
    return render_template('store/shop.html', products=products, categories=categories, bundles=bundles,
                           active_cat=active_cat, concern=concern, search=search, guides=guides_for([concern['slug']] if concern else [], 3), popular=_popular(products))


def guides_for(concerns, limit):
    """Published guides about these concerns, as dicts with a title in the visitor's language."""
    slugs = list(dict.fromkeys(slug for c in concerns for slug in guides.about(c)))
    if not slugs:
        return []
    found = {p.slug: title for p, title in newest_posts()}
    return [dict(slug=s, title=found[s]) for s in slugs if s in found][:limit]


def _popular(products):
    products = [p for p in products if not p.sold_out]
    picks = [storefront.key(n) for n in storefront.HOME_PICKS]
    if json_setting('home_picks', None) is not None:
        return [p for p in best_sellers(products) if p.image]
    return sorted((p for p in products if storefront.key(p.name) in picks and p.image),
                  key=lambda p: picks.index(storefront.key(p.name)))


def best_sellers(products):
    """The home page's best sellers, in the order chosen in the admin."""
    chosen = json_setting('home_picks', None)
    if chosen is not None:
        by_id = {p.id: p for p in products}
        return [by_id[i] for i in chosen if i in by_id]
    picks = [storefront.key(n) for n in storefront.HOME_PICKS]
    return sorted((p for p in products if p.featured),
                  key=lambda p: picks.index(storefront.key(p.name)) if storefront.key(p.name) in picks else len(picks))


def top_products(products):
    """Three products beside the question at the top of the home page, for each of its tabs."""
    chosen = json_setting('hero_picks', {})
    by_key = {storefront.key(p.name): p for p in products if p.image}
    by_id = {p.id: p for p in by_key.values()}
    return {group: ([by_id[i] for i in chosen[group] if i in by_id] if group in chosen
                    else [by_key[storefront.key(n)] for n in names if storefront.key(n) in by_key])[:3]
            for group, names in storefront.HERO_PICKS.items()}


def customer_posts(everything=False):
    """{'reviews': [...], 'parcels': [...]}: pictures customers sent, in the order set in the admin."""
    posts = json_setting('customer_posts', storefront.CUSTOMER_POSTS)
    return posts if everything else {kind: [p for p in posts.get(kind, []) if not p.get('off')] for kind in ('reviews', 'parcels')}


@app.template_global()
def post_picture(image):
    return image if image.startswith('http') else url_for('static', filename='img/customers/' + image)


@app.route('/sets')
@cached_page()
def sets():
    bundles = _with_bundle_items(Bundle.query).filter_by(in_stock=True).order_by(Bundle.id).all()
    if not bundles:
        return redirect(url_for('shop'))
    products = _with_card_data(Product.query).filter_by(in_stock=True).all()
    return render_template('store/sets.html', bundles=bundles, popular=_popular(products)[:4])


@app.route('/search.json')
def search_index():
    return jsonify(copies.data('search_index' + offers.stamp(), _search_index))


def _search_index():
    """The shop in short, for what store.js shows by itself: search suggestions, recently seen
    products, "order again" and the one suggestion in the cart."""
    products = _with_card_data(Product.query).filter_by(in_stock=True).all()
    order = {k: i for i, k in enumerate(storefront.BY_KEY)}
    products.sort(key=lambda p: (not p.image, not p.featured, order.get(storefront.key(p.name), len(order))))
    ids = {storefront.key(p.name): p.id for p in products if p.image and not p.sold_out}

    def sizes(p):
        return [dict(label=v.label.strip(), price=v.price) for v in p.variants if v.in_stock]

    def goes(name):
        return [ids[k] for k in storefront.goes_with(name) if k in ids][:4]

    bundles = [dict(id=b.id, sold=b.sold_out, name=b.name, bn=storefront.bn_name(b.name), price=b.price, image=sized_image_url(b.image, 100),
                    has=[bi.product_id for bi in b.items],
                    goes=[i for bi in b.items for i in goes(bi.product.name)])
               for b in Bundle.query.filter_by(in_stock=True).all()]
    return dict(
        bundles=bundles,
        products=[dict(id=p.id, sold=p.sold_out, cat=p.category.name, sizes=sizes(p), goes=goes(p.name), name=p.name, bn=storefront.bn_name(p.name), price=p.price, tint=p.category.slug,
                       image=sized_image_url(p.image, 100), words=storefront.search_words(p.name, p.category.name),
                       parts=storefront.search_parts(p.name)) for p in products],
        concerns=[dict(slug=c['slug'], bn=c['bn'], en=c['en'], tint=storefront.GROUP_TINT[c['group']],
                       words=storefront.CONCERN_WORDS.get(c['slug'], '')) for c in storefront.CONCERNS])


@app.route('/manifest.webmanifest')
def web_app():
    """Lets a phone keep the shop on its home screen, with its own icon and without the browser around it."""
    def picture(name, size, purpose='any'):
        return dict(src=url_for('static', filename=f'img/{name}.png'), sizes=f'{size}x{size}', type='image/png', purpose=purpose)
    response = jsonify(
        id='/', start_url='/', scope='/', display='standalone', lang=visitor_lang(),
        name='Bohubrihi Organics', short_name=T('বহুব্রীহি', 'Bohubrihi'),
        description=T('বাংলাদেশে হাতে তৈরি ত্বক, চুল আর শরীরের যত্ন।', 'Handmade skin, hair and body care from Bangladesh.'),
        background_color='#fbfcfa', theme_color='#2d3b21',
        icons=[picture('app-192', 192), picture('app-512', 512), picture('app-512-round', 512, 'maskable')],
        shortcuts=[dict(name=T('সব প্রোডাক্ট', 'All products'), url='/shop'), dict(name=T('কার্ট', 'Cart'), url='/cart')])
    response.mimetype = 'application/manifest+json'
    response.vary.update(['Accept-Language', 'Cookie'])
    return response


@app.route('/customers')
@cached_page()
def customers():
    typed = [t for t in Testimonial.query.filter_by(active=True).order_by(Testimonial.created_at.desc()).all() if t.star_rating]
    return render_template('store/customers.html', typed=typed)


def _related_products(product, limit=4):
    """Products the guide suggests for the same concern, then others in the category."""
    names = [n for c in storefront.concerns_for(product.name) for n in c['products']]
    wanted = list(dict.fromkeys(storefront.key(n) for n in names))
    others = [p for p in _with_card_data(Product.query).filter(Product.in_stock.is_(True), Product.id != product.id).all() if not p.sold_out]
    matches = sorted((p for p in others if storefront.key(p.name) in wanted),
                     key=lambda p: wanted.index(storefront.key(p.name)))
    same_category = [p for p in others if p.category_id == product.category_id and p not in matches]
    return sorted(matches + same_category, key=lambda p: not p.image)[:limit]  # products with a photo first


@app.route('/product/<int:pid>')
@cached_page(unless=lambda: bool(session.get('_flashes')))
def product_detail(pid):
    product = db.session.get(Product, pid)
    if not product and pid < (db.session.query(db.func.max(Product.id)).scalar() or 0):
        return redirect(url_for('shop'), 301)  # a product that was deleted
    if not product:
        abort(404)
    if not product.in_stock:  # not for good: it may be sold again
        return redirect(url_for('shop', category=product.category.slug))
    variants = ProductVariant.query.filter_by(product_id=pid).order_by(ProductVariant.sort_order).all()
    product_images = ProductImage.query.filter_by(product_id=pid).order_by(ProductImage.sort_order).all()
    related = _related_products(product)
    reviews = Review.query.filter_by(product_id=pid, approved=True)\
                          .order_by(Review.created_at.desc()).all()
    avg_rating = round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else None
    faqs = ProductFAQ.query.filter_by(product_id=pid).order_by(ProductFAQ.sort_order).all()
    # Customer quotes from the home page that name this product.
    bn = storefront.bn_name(product.name)
    quotes = [t for t in Testimonial.query.filter_by(active=True).all()
              if storefront.key(product.name) in storefront.key(t.review_text) or (bn and bn in t.review_text)]
    about, parts = product.description, product.ingredients
    if visitor_lang() == 'en':
        about = product_text.in_english(product.name, about, product_text.description)
        parts = product_text.in_english(product.name, parts, product_text.ingredients)
    sizes = [(v.label, v.price) for v in variants if v.in_stock] or [(product.weight, product.price)]
    asked = questions.questions(product.name, storefront.show_name(product.name, visitor_lang()), sizes, delivery_fees().values(), charge('cod_percent'), visitor_lang())
    return render_template('store/product.html', asked=asked, guides=guides_for([c['slug'] for c in storefront.concerns_for(product.name)], 2),
                           delivery_most=charges_for(_grams(product.weight), product.price, 'outside'),
                           quotes=quotes[:3], posts=storefront.posts_about(product.name, customer_posts()['reviews']), product=product, variants=variants,
                           about=about, parts=parts,
                           product_images=product_images, related=related,
                           reviews=reviews, avg_rating=avg_rating, faqs=faqs)


@app.route('/bundle/<int:bid>')
@cached_page()
def bundle_detail(bid):
    bundle = db.session.get(Bundle, bid)
    if not bundle or not bundle.in_stock:
        return redirect(url_for('sets'))
    return render_template('store/bundle.html', bundle=bundle,
                           delivery_most=order_charges([dict(price=bundle.price, qty=1, type='bundle', id=bundle.id, name=bundle.name)], 'outside'))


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
        flash(T('নাম আর কয় স্টার দেবেন, দুটোই দিন।', 'Please give your name and a star rating.'), 'error')
        return redirect(url_for('product_detail', pid=pid))
    if not too_many('review', 5, 60):  # a robot gets the same thank you, but nothing is saved
        db.session.add(Review(product_id=pid, customer_name=name[:100], rating=rating, comment=comment[:3000]))
        db.session.commit()
    flash(T('ধন্যবাদ! আমরা দেখে নিয়ে রিভিউটা এখানে দেখাব।', 'Thank you! Your review will appear once we have checked it.'), 'success')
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
        if not record or not record.in_stock or record.sold_out:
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


def _grams(label):
    """'120ml' or '60g' -> 120 or 60. Millilitres count as grams; the pack itself isn't counted."""
    m = re.match(r'\s*(\d+(?:\.\d+)?)\s*(kg|g|ml|l)\b', label or '', re.I)
    return float(m[1]) * (1000 if m[2].lower() in ('kg', 'l') else 1) if m else 0


def cart_weights():
    """Grams for everything that can be in a cart, by 'type_id|name'. Checkout.html uses the same table."""
    weights, regular = {}, {}
    for p in _with_card_data(Product.query).all():
        same_price = next((v.label for v in p.variants if v.full_price == p.full_price), None)
        regular[p.id] = weights[f'product_{p.id}|{p.name}'] = _grams(same_price or p.weight)
        for v in p.variants:
            weights[f'product_{p.id}|{p.name} – {v.label.strip()}'] = _grams(v.label)
    for b in Bundle.query.options(selectinload(Bundle.items)).all():
        weights[f'bundle_{b.id}|{b.name}'] = sum(regular.get(i.product_id, 0) * i.quantity for i in b.items)
    return weights


def order_charges(items, zone, discount=0):
    """Delivery, weight and cash-on-delivery charges. checkout.html shows the same sums."""
    subtotal = sum(i['price'] * i['qty'] for i in items) - discount
    weights = cart_weights()
    return charges_for(sum(weights.get(f"{i['type']}_{i['id']}|{i['name']}", 0) * i['qty'] for i in items), subtotal, zone)


def charges_for(grams, subtotal, zone):
    fees = delivery_fees()
    delivery = fees.get(zone, fees['outside'])
    weight = max(0, math.ceil(grams / 1000) - 1) * charge('fee_kg')
    cod = math.ceil((subtotal + delivery + weight) * charge('cod_percent') / 100)
    return delivery + weight + cod


def clean_phone(raw):
    """A Bangladeshi mobile number as 01XXXXXXXXX, or '' if it isn't one. Accepts Bangla digits and +88."""
    digits = re.sub(r'\D', '', (raw or '').translate(str.maketrans('০১২৩৪৫৬৭৮৯', '0123456789')))
    digits = re.sub(r'^(?:00)?88(?=01)', '', digits)
    return digits if re.fullmatch(r'01[3-9]\d{8}', digits) else ''


def _checkout_numbers():
    """What the checkout page needs to add up the total: old prices and weights, by 'type_id|name'."""
    prices = {}
    for p in _with_card_data(Product.query).all():
        prices[f'product_{p.id}|{p.name}'] = p
        for v in p.variants:
            prices[f'product_{p.id}|{p.name} – {v.label.strip()}'] = v
    for b in _with_bundle_items(Bundle.query).all():
        prices[f'bundle_{b.id}|{b.name}'] = b
    return {key: x.original_price for key, x in prices.items() if (x.original_price or 0) > x.price}, cart_weights()


def render_checkout(updated_cart=None):
    # Only for showing the total; the order itself is always priced from the database.
    orig_prices, weights = copies.data('checkout_numbers' + offers.stamp(), _checkout_numbers) if updated_cart is None else _checkout_numbers()
    for item in updated_cart or []:
        item['bn'] = storefront.bn_name(item['name'].partition(' – ')[0])
    return render_template('store/checkout.html', orig_prices=orig_prices, updated_cart=updated_cart,
                           weights=weights, has_coupon=deals.any_coupon())


_ordering = threading.Lock()


@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if request.method == 'POST':
        cart_data = request.form.get('cart_data', '[]')
        try:
            items, changed = price_cart(json.loads(cart_data))
        except ValueError:
            flash(T('কার্টে একটা সমস্যা হয়েছে। প্রোডাক্টগুলো আবার যোগ করে দেখুন।', 'Something went wrong with your cart. Please add the products again.'), 'error')
            return redirect(url_for('cart'))
        if changed:
            # Never charge an amount the customer has not seen.
            return render_checkout(updated_cart=items)
        if not items:
            flash(T('কার্ট এখনো খালি।', 'Your cart is empty.'), 'error')
            return redirect(url_for('cart'))
        subtotal = sum(i['price'] * i['qty'] for i in items)
        zone = request.form.get('zone', '').strip().lower()
        phone = clean_phone(request.form.get('phone'))
        if not phone:
            flash(T('মোবাইল নম্বরটা ঠিক নেই। ০১ দিয়ে শুরু ১১ সংখ্যার নম্বর দিন।', 'That mobile number does not look right. Enter 11 digits starting with 01.'), 'error')
            return render_checkout()
        def typed(field, longest):
            return request.form.get(field, '').strip()[:longest]
        name, address = typed('name', 200), typed('address', 1000)
        city = typed('city', 100) or ('Dhaka' if zone == 'dhaka' else '')
        if not name or not address or not city or zone not in delivery_fees():
            flash(T('নাম, এলাকা আর পুরো ঠিকানা দিন।', 'Please give your name, area and full address.'), 'error')
            return render_checkout()
        coupon, problem = None, ''
        if request.form.get('coupon'):
            coupon, problem = deals.look_up(request.form['coupon'], subtotal)
        discount = coupon.off(subtotal) if coupon else 0
        total = subtotal - discount + order_charges(items, zone, discount)
        order = Order(customer_name=name, customer_email=typed('email', 200), customer_phone=phone,
                      address=address, city=city, items_json=json.dumps(items),
                      total=total, notes=typed('notes', 2000), coupon=coupon.code if coupon else '', discount=discount,
                      user_id=session.get('user_id'))
        with _ordering:
            # A second tap on the button sends the same order again. It gets the first one back.
            first = Order.query.filter(Order.customer_phone == phone, Order.customer_name == name, Order.address == address,
                                       Order.items_json == order.items_json, Order.total == order.total,
                                       Order.status != 'cancelled',
                                       Order.created_at > datetime.utcnow() - timedelta(minutes=10)).first()
            if not first:
                if coupon:
                    problem = deals.used_up(coupon, phone)
                try:
                    higher = total > float(request.form.get('seen') or total) + 1  # the charges or the coupon changed meanwhile
                except ValueError:
                    higher = False
                if not problem and not higher:
                    db.session.add(order)
                    db.session.commit()
        if not first and (problem or higher):
            # Never charge an amount the customer has not seen.
            flash(problem and problem + T(' মোট টাকা দেখে আবার অর্ডার করুন।', ' Please check the total and order again.')
                  or T('চার্জ বদলেছে। মোট টাকা দেখে আবার অর্ডার করুন।', 'The charges have changed. Please check the total and order again.'), 'error')
            return render_checkout()
        if first:
            order = first
        else:
            after_order(order, items)
        if order.id not in session.get('my_orders', []):
            session['my_orders'] = (session.get('my_orders', []) + [order.id])[-10:]
        return redirect(url_for('order_success', oid=order.id))
    return render_checkout()


def help_page(slug):
    page = db.session.get(Page, slug)
    lang = visitor_lang()
    return render_template('store/page.html', page=page,
                           title=site_text.page_title(slug, page.title if page else '', lang),
                           body=site_text.page_body(slug, page.body if page else '', lang))


@app.route('/about')
@cached_page()
def about():
    return help_page('about')


@app.route('/faq')
@cached_page()
def faq():
    return help_page('faq')


@app.route('/shipping')
@cached_page()
def shipping():
    return help_page('shipping')


@app.route('/returns')
@cached_page()
def returns():
    return help_page('returns')


@app.route('/privacy')
@cached_page()
def privacy():
    return help_page('privacy')


def newest_posts(limit=None):
    """[(post, title in the visitor's language)]"""
    return [(p, p.titles[visitor_lang()]) for p in copies.data('post_titles', _post_titles)[:limit]]


def _post_titles():
    """Reads how long a guide is, not the guide itself. The same title and length as ours means nobody rewrote it."""
    B = BlogPost
    rows = db.session.query(B.slug, B.cover_image, B.title, db.func.length(B.body)).filter_by(published=True).order_by(B.created_at.desc(), B.id)

    def titles(slug, title, length):
        ours = guides.BY_SLUG.get(slug)
        same = ours and title == ours['title'][0] and length == len(ours['body'][0])
        return {'bn': title, 'en': ours['title'][1] if same else title}
    return [SimpleNamespace(slug=slug, cover_image=cover, titles=titles(slug, title, length)) for slug, cover, title, length in rows]


@app.route('/blog')
@cached_page()
def blog_index():
    return render_template('store/blog.html', posts=newest_posts())


@app.route('/blog/<slug>')
@cached_page()
def blog_post(slug):
    post = BlogPost.query.filter_by(slug=slug, published=True).first_or_404()
    title, body = guides.in_language(post, visitor_lang())
    concerns = [c for c in storefront.CONCERNS if c['slug'] in guides.BY_SLUG.get(slug, {}).get('concerns', [])]
    order = [storefront.key(n) for c in concerns for n in c['products']]
    products = [p for p in _with_card_data(Product.query).filter_by(in_stock=True).all() if storefront.key(p.name) in order] if order else []
    products.sort(key=lambda p: (p.sold_out, not p.image, order.index(storefront.key(p.name))))
    return render_template('store/blog_post.html', post=post, title=title, body=body, concerns=concerns, products=products[:4])


@app.route('/sitemap.xml')
def sitemap():
    response = make_response(copies.data('sitemap', _sitemap))
    response.mimetype = 'application/xml'
    return response


@app.route('/products.xml')
def product_feed():
    """The product list for Google Merchant Center and a Facebook catalogue. They read it by themselves every day."""
    response = make_response(copies.data('product_feed' + offers.stamp(), _product_feed))
    response.mimetype = 'application/xml'
    return response


def _product_feed():
    # The ids are the ones store.js reports, so an ad can show what someone looked at.
    products = Product.query.options(selectinload(Product.category), selectinload(Product.variants), defer(Product.ingredients)).filter_by(in_stock=True).order_by(Product.id).all()
    return render_template('products.xml', products=[p for p in products if p.image],
                           in_english=lambda name, text: product_text.in_english(name, text, product_text.description))


@app.route('/prices.json')
def price_feed():
    """Every size of every product on sale with today's price. The staff area reads it, so its price list is never old."""
    response = make_response(copies.data('price_feed' + offers.stamp(), _price_feed))
    response.mimetype = 'application/json'
    return response


def _price_feed():
    products = _with_card_data(Product.query).filter_by(in_stock=True).order_by(Product.name).all()
    size = lambda label, x: dict(size=label or '', price=round(x.price), usual=round(x.full_price))
    return json.dumps(dict(products=[
        dict(name=p.name, part=c.name, sizes=[size(v.label, v) for v in sorted(p.variants, key=lambda v: v.sort_order or 0) if v.in_stock] or [size(p.weight, p)])
        for c in Category.query.order_by(Category.sort_order).all() for p in products if p.category_id == c.id]), ensure_ascii=False)


def _sitemap():
    """Every page worth finding, in both languages, for Google Search Console."""
    full = filled_sections()
    pages = [('/', '', None), ('/shop', '', None)]
    if full['sets']:
        pages.append(('/sets', '', None))
    pages += [('/shop', f'?category={c.slug}', None) for c in Category.query.order_by(Category.sort_order).all()
              if c.id in full['categories']]
    pages += [('/shop', f"?concern={c['slug']}", None) for c in storefront.CONCERNS]
    pages += [(f'/product/{p.id}', '', image_url(p.image)) for p in _with_card_data(Product.query).filter_by(in_stock=True).order_by(Product.id).all()]
    pages += [(f'/bundle/{b.id}', '', None) for b in Bundle.query.filter_by(in_stock=True).order_by(Bundle.id).all()]
    if full['blog']:
        pages.append(('/blog', '', None))
        pages += [(f'/blog/{p.slug}', '', None) for p, _ in newest_posts()]
    pages += [(path, '', None) for path in ('/customers', '/about', '/faq', '/shipping', '/returns')]
    return render_template('sitemap.xml', pages=pages)


@app.route('/llms.txt')
def llms_txt():
    """The shop in short for AI assistants (llmstxt.org)."""
    response = make_response(copies.data('llms_txt' + offers.stamp(), _llms_txt))
    response.mimetype = 'text/plain'
    return response


def _llms_txt():
    products = _with_card_data(Product.query).filter_by(in_stock=True).order_by(Product.name).all()
    groups = [(c.name, [p for p in products if p.category_id == c.id])
              for c in Category.query.order_by(Category.sort_order).all()]
    return render_template('llms.txt', groups=[g for g in groups if g[1]],
                           sets=Bundle.query.filter_by(in_stock=True).order_by(Bundle.id).all())


@app.route('/.well-known/ard.json')
@app.route('/.well-known/ai-catalog.json')
def ard_manifest():
    """What AI agents can read here (agenticresourcediscovery.org). Both addresses must give the same answer."""
    publisher = seo.SITE.split('//www.')[1]
    return jsonify(specVersion='1.0', host=dict(displayName=seo.BRAND), entries=[dict(
        identifier=f'urn:air:{publisher}:product-feed',
        displayName='Bohubrihi Organics product feed',
        type='application/rss+xml',
        url=f'{seo.SITE}/products.xml',
        description='Skin, hair and body care made in Bangladesh, with prices in taka, pictures and links.',
        representativeQueries=['Where can I buy handmade soap in Bangladesh?',
                               'Hair oil and shampoo with cash on delivery in Bangladesh',
                               'What does Bohubrihi Organics sell and what does it cost?'])])


@app.route('/robots.txt')
def robots():
    response = make_response(f'User-agent: *\nDisallow: /admin\n\nSitemap: {seo.SITE}/sitemap.xml\n')
    response.mimetype = 'text/plain'
    return response


@app.errorhandler(404)
def not_found(error):
    if request.path.startswith('/static/'):
        return error
    if request.path.startswith('/admin'):
        return (render_template('admin/missing.html'), 404) if session.get('admin_logged_in') else redirect(url_for('admin_login'))
    if request.path.endswith('/') and request.path.strip('/') and request.method == 'GET':  # /shop/ is /shop
        return redirect(f"{request.script_root}/{request.path.strip('/')}", 301)
    # Robots ask for many addresses that don't exist, so this page is kept ready too.
    key = f'404|{offers.stamp()}|{visitor_lang()}|{request.script_root}'
    page = cache.get(key)
    if page is None:
        products = _with_card_data(Product.query).filter_by(in_stock=True).all()
        page = render_template('store/404.html', popular=_popular(products)[:4])
        cache.set(key, page, timeout=3600)
    return page, 404


@app.errorhandler(500)
def broken(error):
    """Something failed on our side. Uses no database, because that may be what failed."""
    return f'''<!DOCTYPE html><html lang="{visitor_lang()}"><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>Bohubrihi Organics</title>
<body style="font:18px/1.6 'Nirmala UI',system-ui,sans-serif;max-width:32rem;margin:15vh auto;padding:0 20px;color:#22301a;background:#fbfcfa">
<h1 style="font-size:1.6rem">{T('একটা সমস্যা হয়েছে', 'Something went wrong')}</h1>
<p>{T('একটু পরে আবার চেষ্টা করুন। আপনার কার্ট ঠিক আছে।', 'Please try again in a moment. Your cart is still there.')}</p>
<p><a href="" style="color:#2d3b21;font-weight:600">{T('আবার চেষ্টা করুন', 'Try again')}</a> · <a href="https://m.me/bohubrihicosmeticsofficial1908" style="color:#2d3b21;font-weight:600">{T('মেসেঞ্জারে অর্ডার করুন', 'Order on Messenger')}</a></p>''', 500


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
            flash(T('সব ঘর পূরণ করুন।', 'Please fill in all fields.'), 'error')
        elif len(name) > 200 or len(email) > 200 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
            flash(T('ইমেইল ঠিকানাটা ঠিক নেই।', 'That email address does not look right.'), 'error')
        elif password != confirm_password:
            flash(T('দুইবার লেখা পাসওয়ার্ড মেলেনি।', 'Passwords do not match.'), 'error')
        elif len(password) < 6:
            flash(T('পাসওয়ার্ড অন্তত ৬ অক্ষরের দিন।', 'Password must be at least 6 characters.'), 'error')
        elif User.query.filter_by(email=email).first():
            flash(T('এই ইমেইলে একটা একাউন্ট আগে থেকেই আছে।', 'An account with this email already exists.'), 'error')
        else:
            user = User(name=name, email=email, password_hash=generate_password_hash(password))
            db.session.add(user)
            db.session.commit()
            session['user_id'] = user.id
            flash(T(f'স্বাগতম, {user.name}!', f'Welcome, {user.name}!'), 'success')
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
        if too_many(f'login {email}', 10, 15, add=False):
            flash(T('অনেকবার চেষ্টা হয়েছে। ১৫ মিনিট পরে আবার চেষ্টা করুন।', 'Too many tries. Please try again in 15 minutes.'), 'error')
            return render_template('store/login.html', next_url=request.form.get('next', ''))
        if user and check_password(user, password):
            session['user_id'] = user.id
            next_url = request.form.get('next', '')
            # Only pages of this site: a link could otherwise send people to a fake one after login.
            safe = re.match(r'/(?![/\\])[^\s\\]*$', next_url)
            return redirect(next_url if safe else url_for('store_account'))
        too_many(f'login {email}', 10, 15)
        flash(T('ইমেইল বা পাসওয়ার্ড মেলেনি।', 'Invalid email or password.'), 'error')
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
        if too_many('admin login', 10, 15, add=False):
            return render_template('admin/login.html', error='Too many tries. Wait 15 minutes and try again.'), 429
        if check_admin_password(pw):
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        if len(ADMIN_PASSWORD) < MIN_ADMIN_PASSWORD_LENGTH:
            error = f'Admin login is off until ADMIN_PASSWORD ({MIN_ADMIN_PASSWORD_LENGTH}+ characters) is set on the server.'
        else:
            too_many('admin login', 10, 15)
            error = 'Wrong password. Capital and small letters matter. If you forgot it, ask the owner of the website.'
    return render_template('admin/login.html', error=error)


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))


def _seed_product_faqs():
    have = {pid for pid, in db.session.query(ProductFAQ.product_id).distinct()}
    changed = False
    for pid, in db.session.query(Product.id).all():
        if pid not in have:
            for i, (q, a) in enumerate(site_text.PRODUCT_FAQS):
                db.session.add(ProductFAQ(product_id=pid, question=q, answer=a, sort_order=i))
            changed = True
    if changed:
        db.session.commit()


app.config['TOO_MANY'] = too_many
deals = offers.setup(app, db, copies, T, price_cart, clean_phone, too_many, Order)
VisitEvent = insights.setup(app, db, Order, admin_required)
admin.setup(app, SimpleNamespace(**globals()))
slack_status.setup(app, db, Order, lambda: SlackClient(token=SLACK_BOT_TOKEN, timeout=8), SLACK_CHANNEL)

def lock_tables(engine):
    """Supabase has its own web address for every table. This closes it for all of them, new ones too; the shop owns the tables, so it still gets in."""
    if engine.dialect.name != 'postgresql':
        return
    with engine.connect() as conn:
        todo = conn.execute(db.text("""SELECT 'ALTER TABLE public.' || quote_ident(c.relname) || ' ENABLE ROW LEVEL SECURITY' FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') AND NOT c.relrowsecurity""")).scalars().all()
        conn.rollback()
        done = 0
        for stmt in todo:
            try:
                conn.execute(db.text("SET LOCAL lock_timeout = '3s'"))  # a busy table waits for the next start, not the visitors
                conn.execute(db.text(stmt))
                conn.commit()
                done += 1
            except Exception as e:
                conn.rollback()
                _log(f'ERROR: could not close a table to the outside. {stmt}: {type(e).__name__}')
        if done:
            _log(f'Closed {done} tables to the outside.')


with app.app_context():
    db.create_all()
    lock_tables(db.engine)
    with db.engine.connect() as conn:
        for stmt in [
            'ALTER TABLE product ADD COLUMN short_description TEXT',
            'ALTER TABLE "order" ADD COLUMN user_id INTEGER',
            'ALTER TABLE "order" ADD COLUMN coupon VARCHAR(40)',
            'ALTER TABLE "order" ADD COLUMN discount FLOAT',
            # Steps that are gone: a parcel is confirmed until it is delivered or cancelled.
            '''UPDATE "order" SET status = 'confirmed' WHERE status IN ('shipped', 'processing')''',
        ]:
            try:
                conn.execute(db.text(stmt))
                conn.commit()
            except Exception:
                conn.rollback()
    seed_data()
    _seed_pages()
    _seed_product_faqs()


def _pages_to_warm():
    return (['/', '/shop', '/sets', '/search.json'] + [f'/shop?category={c.slug}' for c in _filled_sections()['menu']]
            + [f"/shop?concern={c['slug']}" for c in storefront.CONCERNS]
            + (['/blog'] + [f'/blog/{slug}' for slug, in db.session.query(BlogPost.slug).filter_by(published=True)] if _filled_sections()['blog'] else [])
            + [f'/product/{pid}' for pid, in db.session.query(Product.id).filter_by(in_stock=True)])


if 'gunicorn' in sys.modules:  # the real web server, not a script that imports this file
    copies.warm_paths = _pages_to_warm

    def _start():
        import sync_catalog
        sync_catalog.update_once('new-website-2026-12')
        sync_catalog.update_prices()
        sync_catalog.update_texts()
        sync_catalog.update_pictures()
        sync_catalog.update_pages()
        sync_catalog.add_guides()
        sync_catalog.start_sold_out()
        copies.clear()
    # In the background, because the server stops a start that takes longer than 30 seconds.
    threading.Thread(target=_start, daemon=True).start()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
