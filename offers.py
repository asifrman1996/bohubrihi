"""Sales with dates, and coupon codes (Admin > Offers).

A sale lowers the price of products for as long as it runs. The price typed in the admin is never changed:
Product.price gives today's price, Product.full_price the typed one. A set gets cheaper together with the
products in it, so it always stays the better buy.
A coupon takes money off the products in one order. The server works both out; the browser only shows them.
"""
import json
import re
from datetime import datetime, timedelta

from flask import g, has_app_context, has_request_context, jsonify, request

_read = lambda: []   # setup() replaces it


def today():
    """The date in Bangladesh. The server's clock is six hours behind."""
    return (datetime.utcnow() + timedelta(hours=6)).date()


def when(starts, ends, active=True):
    """'on', 'waiting', 'over' or 'off'."""
    if not active:
        return 'off'
    if starts and starts > today():
        return 'waiting'
    return 'over' if ends and ends < today() else 'on'


def live():
    """The sales running today: [(id, percent, set of product ids, or None for everything)]."""
    if not has_app_context():
        return []
    if 'sales' not in g:
        g.sales = [(s['id'], s['percent'], s['products']) for s in _read() if when(s['starts'], s['ends']) == 'on']
    return g.sales


def stamp():
    """Different whenever another sale is running, so that no page kept from before shows an old price."""
    return ','.join(f'{i}:{percent}' for i, percent, _ in live())


def percent_off(product_id):
    return max((percent for _, percent, products in live() if products is None or product_id in products), default=0)


def cut(price, percent):
    """Whole taka."""
    return float(int(price * (100 - percent) / 100 + .5))


class Priced:
    """price and original_price are what a customer sees today; full_price and old_price are what the admin typed."""
    @property
    def sale_percent(self):
        return percent_off(getattr(self, 'product_id', None) or self.id)

    @property
    def price(self):
        percent = self.sale_percent if self.full_price else 0
        return cut(self.full_price, percent) if percent else self.full_price

    @price.setter
    def price(self, value):
        self.full_price = value

    @property
    def original_price(self):
        return max(self.old_price or 0, self.full_price) if self.sale_percent else self.old_price

    @original_price.setter
    def original_price(self, value):
        self.old_price = value


class PricedSet:
    def _share(self):
        """How much of the usual price is left after today's sales on what is inside."""
        if not live():
            return 1
        usual = sum(i.product.full_price * i.quantity for i in self.items if i.product)
        return sum(i.product.price * i.quantity for i in self.items if i.product) / usual if usual else 1

    @property
    def price(self):
        share = self._share()
        return float(round(self.full_price * share)) if share != 1 else self.full_price

    @price.setter
    def price(self, value):
        self.full_price = value

    @property
    def original_price(self):
        share = self._share()
        return float(round(self.old_price * share)) if share != 1 else self.old_price

    @original_price.setter
    def original_price(self, value):
        self.old_price = value


def tidy(code):
    return re.sub(r'\s+', '', code or '').upper()[:40]


def setup(app, db, copies, T, price_cart, clean_phone, too_many, Order):
    class Sale(db.Model):
        __tablename__ = 'sales'
        id = db.Column(db.Integer, primary_key=True)
        name = db.Column(db.String(100), nullable=False)
        percent = db.Column(db.Integer, nullable=False)
        starts = db.Column(db.Date)
        ends = db.Column(db.Date)
        products = db.Column(db.Text, default='')    # JSON list of product ids; '' is everything
        active = db.Column(db.Boolean, default=True)
        made_at = db.Column(db.DateTime, default=datetime.utcnow)

        @property
        def product_ids(self):
            return json.loads(self.products) if self.products else None

        @property
        def state(self):
            return when(self.starts, self.ends, self.active)

    class Coupon(db.Model):
        __tablename__ = 'coupons'
        id = db.Column(db.Integer, primary_key=True)
        code = db.Column(db.String(40), nullable=False, unique=True)
        percent = db.Column(db.Integer, default=0)   # either this
        taka = db.Column(db.Integer, default=0)      # or this
        minimum = db.Column(db.Integer, default=0)
        starts = db.Column(db.Date)
        ends = db.Column(db.Date)
        most_uses = db.Column(db.Integer, default=0)  # 0 is no limit
        once = db.Column(db.Boolean, default=False)   # one order for each mobile number
        active = db.Column(db.Boolean, default=True)
        made_at = db.Column(db.DateTime, default=datetime.utcnow)

        @property
        def state(self):
            return when(self.starts, self.ends, self.active)

        def off(self, subtotal):
            """checkout.html works out the same number."""
            return min(int(subtotal), int(subtotal * self.percent / 100) if self.percent else self.taka)

    with app.app_context():
        # Supabase has its own web address for every table. This closes it for these; the shop still gets in.
        if db.engine.dialect.name == 'postgresql':
            for table in (Sale.__table__, Coupon.__table__):
                table.create(db.engine, checkfirst=True)
                with db.engine.begin() as connection:
                    connection.execute(db.text(f'ALTER TABLE {table.name} ENABLE ROW LEVEL SECURITY'))

    def read_sales():
        return [dict(id=s.id, percent=s.percent, starts=s.starts, ends=s.ends,
                     products=None if s.product_ids is None else frozenset(s.product_ids))
                for s in Sale.query.filter_by(active=True).all()]

    global _read
    _read = lambda: (read_sales() if has_request_context() and request.path.startswith('/admin')
                     else copies.data('sales', read_sales))

    def used(coupon, phone=None):
        q = Order.query.filter(Order.coupon == coupon.code, Order.status != 'cancelled')
        return (q.filter_by(customer_phone=phone) if phone else q).count()

    def look_up(code, subtotal):
        """(coupon, what is wrong with it)"""
        coupon = Coupon.query.filter_by(code=tidy(code)).first()
        if not coupon or coupon.state in ('off', 'waiting'):
            return None, T('এই কুপন কোডটা ঠিক নেই।', 'This coupon code is not valid.')
        if coupon.state == 'over':
            return None, T('এই কুপনের মেয়াদ শেষ।', 'This coupon has ended.')
        if subtotal < coupon.minimum:
            return None, T(f'এই কুপন ৳{coupon.minimum:,} বা তার বেশি টাকার প্রোডাক্টে চলবে।', f'This coupon needs products worth ৳{coupon.minimum:,} or more.')
        return coupon, ''

    def used_up(coupon, phone):
        if coupon.most_uses and used(coupon) >= coupon.most_uses:
            return T('এই কুপন আর বাকি নেই।', 'This coupon has been used up.')
        if coupon.once and phone and used(coupon, phone):
            return T('এই মোবাইল নম্বরে কুপনটা আগে ব্যবহার হয়েছে।', 'This coupon was already used with this mobile number.')
        return ''

    @app.route('/coupon', methods=['POST'])
    def try_coupon():
        if too_many('coupon', 30, 10):
            return jsonify(says=T('অনেকবার চেষ্টা হয়েছে। একটু পরে আবার দিন।', 'Too many tries. Please try again in a few minutes.')), 429
        sent = request.get_json(silent=True)
        try:
            items, _ = price_cart(sent['cart'])
        except (ValueError, TypeError, KeyError):
            return jsonify(says=T('কার্টে একটা সমস্যা হয়েছে।', 'Something is wrong with your cart.')), 400
        coupon, problem = look_up(str(sent.get('code', '')), sum(i['price'] * i['qty'] for i in items))
        problem = problem or used_up(coupon, clean_phone(str(sent.get('phone', ''))))
        if problem:
            return jsonify(says=problem)
        return jsonify(code=coupon.code, percent=coupon.percent, taka=coupon.taka, minimum=coupon.minimum)

    def any_coupon():
        """The checkout only asks for a code when there is one."""
        return any(when(starts, ends) == 'on' for starts, ends in copies.data(
            'coupons', lambda: [(c.starts, c.ends) for c in Coupon.query.filter_by(active=True).all()]))

    from types import SimpleNamespace
    return SimpleNamespace(Sale=Sale, Coupon=Coupon, look_up=look_up, used_up=used_up, used=used, any_coupon=any_coupon)
