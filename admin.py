"""The admin: orders, products, everything on the website that can change, offers and reviews.

app.py calls setup() and passes its own names in as `shop`. Every action answers in one of two ways:
a small JSON message when admin.js asked for it, or a normal page with the same message.
"""
import json
import re
import secrets
from datetime import date, datetime, timedelta

from flask import flash, jsonify, make_response, redirect, render_template, request, url_for
from sqlalchemy.orm import selectinload
from werkzeug.security import generate_password_hash

import offers
import site_text
import storefront

STATUSES = {'pending': 'New', 'confirmed': 'Confirmed', 'delivered': 'Delivered', 'cancelled': 'Cancelled'}
NEXT = {'pending': ('confirmed', 'Confirm'), 'confirmed': ('delivered', 'Mark as delivered')}
DO_NOW = {'pending': 'Call the customer and check the products and address. Then tap Confirm.',
          'confirmed': 'Pack the parcel and give it to the courier. When it has arrived, tap Mark as delivered. If it comes back, cancel it.'}
PER_PAGE = 40
BANNERS = ['', '_2', '_3']
BANNER_FIELDS = ['headline', 'subheadline', 'button_text', 'button_link', 'image_url']
CHARGE_NAMES = [('fee_dhaka', 'Dhaka city', '৳'), ('fee_sub-urban', 'Around Dhaka', '৳'), ('fee_outside', 'Outside Dhaka', '৳'),
                ('fee_kg', 'Each extra kg after the first', '৳'), ('cod_percent', 'Cash on delivery charge', '%')]
LINKS = [('social_facebook', 'Facebook page', 'https://www.facebook.com/…'), ('social_instagram', 'Instagram', 'https://www.instagram.com/…'),
         ('social_tiktok', 'TikTok', 'https://www.tiktok.com/@…'), ('social_youtube', 'YouTube', 'https://www.youtube.com/@…')]
CODES = [('google_verification', 'Google Search Console code', 'Google gives you this once, to prove the website is yours.'),
         ('clarity_id', 'Microsoft Clarity ID', 'Turns on recordings of how visitors use the website.')]


def bd(moment, pattern='%d %b, %I:%M %p'):
    """The time in Bangladesh; the database keeps UTC."""
    return (moment + timedelta(hours=6)).strftime(pattern).lstrip('0') if moment else ''


def ago(moment):
    minutes = int((datetime.utcnow() - moment).total_seconds() // 60)
    if minutes < 1:
        return 'just now'
    if minutes < 60:
        return f'{minutes} min ago'
    if minutes < 24 * 60:
        return f'{minutes // 60} hr ago'
    days = (offers.today() - (moment + timedelta(hours=6)).date()).days
    return 'yesterday' if days == 1 else f'{days} days ago' if days < 7 else bd(moment, '%d %b %Y')


def number(raw, lowest=0, highest=1000000):
    """A typed number, or None. Bangla digits and commas are fine."""
    raw = str(raw if raw is not None else '').translate(str.maketrans('০১২৩৪৫৬৭৮৯', '0123456789')).replace(',', '').replace('৳', '').strip()
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if lowest <= value <= highest else None


def day(raw):
    try:
        return date.fromisoformat(raw or '')
    except ValueError:
        return None


def json_list(raw):
    try:
        value = json.loads(raw or '[]')
    except ValueError:
        return []
    return value if isinstance(value, list) else []


def ids(raw):
    return [i for i in json_list(raw) if type(i) is int]


def setup(app, shop):
    db, admin_required, image_url, get_setting = shop.db, shop.admin_required, shop.image_url, shop.get_setting
    Product, ProductVariant, ProductImage, ProductFAQ = shop.Product, shop.ProductVariant, shop.ProductImage, shop.ProductFAQ
    Category, Bundle, BundleItem, Order, Review = shop.Category, shop.Bundle, shop.BundleItem, shop.Order, shop.Review
    Page, BlogPost, Testimonial, VisitEvent = shop.Page, shop.BlogPost, shop.Testimonial, shop.VisitEvent
    deals, Sale, Coupon = shop.deals, shop.deals.Sale, shop.deals.Coupon

    app.jinja_env.filters.update(bd=bd, ago=ago, taka=lambda n: f'৳{round(n or 0):,}')

    def quick():
        return request.headers.get('X-Requested-With') == 'admin'

    def done(says, url, **more):
        if quick():
            return jsonify(ok=True, says=says, **more)
        flash(says, 'success')
        return redirect(url)

    def wrong(says, url, field=''):
        """admin.js takes the person to `field` and writes the message there."""
        if quick():
            return jsonify(ok=False, says=says, field=field)
        flash(says, 'error')
        return redirect(url)

    def page(name, **values):
        return render_template(f'admin/{name}.html', **values)

    def save_setting(key, value):
        shop.set_setting(key, value)

    def throw_away(old, new=''):
        """An uploaded picture that is no longer used. Pictures that came with the website stay."""
        if old and old != new and old.startswith('http'):
            shop.delete_uploaded_image(old)

    @app.context_processor
    def admin_values():
        if not request.path.startswith('/admin') or not shop.session.get('admin_logged_in') or quick():
            return {}
        waiting = db.session.query(
            db.select(db.func.count(Order.id)).where(Order.status == 'pending').scalar_subquery(),
            db.select(db.func.count(Review.id)).where(Review.approved.is_(False)).scalar_subquery()).one()
        return dict(new_orders=waiting[0], new_reviews=waiting[1], STATUSES=STATUSES, NEXT=NEXT, DO_NOW=DO_NOW)

    # ── Home ──────────────────────────────────────────────────────

    @app.route('/admin')
    @admin_required
    def admin_dashboard():
        today = offers.today()
        month = today.replace(day=1)
        last_month = (month - timedelta(days=1)).replace(day=1)
        periods = {  # name: (first day, last day, the period before, its name)
            'today': ('Today', today, today, today - timedelta(days=1), today - timedelta(days=1), 'yesterday'),
            'week': ('Last 7 days', today - timedelta(days=6), today, today - timedelta(days=13), today - timedelta(days=7), 'the 7 days before'),
            'month': ('This month', month, today, last_month, month - timedelta(days=1), 'last month')}
        chosen = request.args.get('period') if request.args.get('period') in periods else 'today'
        title, first, last, before_first, before_last, before_name = periods[chosen]
        start = lambda d: datetime(d.year, d.month, d.day) - timedelta(hours=6)

        chart_days = [today - timedelta(days=i) for i in range(29, -1, -1)]
        oldest = min(before_first, chart_days[0])
        orders = [(o, (o.created_at + timedelta(hours=6)).date())
                  for o in Order.query.filter(Order.created_at >= start(oldest), Order.status != 'cancelled').all()]

        def numbers(a, b):
            chosen_orders = [o for o, d in orders if a <= d <= b]
            visitors = db.session.query(db.func.count(db.distinct(VisitEvent.visitor))).filter(
                VisitEvent.at >= start(a), VisitEvent.at < start(b + timedelta(days=1))).scalar()
            return dict(sales=sum(o.goods - (o.discount or 0) for o in chosen_orders), orders=len(chosen_orders), visitors=visitors)

        sold = {}
        for o, d in orders:
            if first <= d <= last:
                for item in o.items:
                    line = sold.setdefault((item.get('type') or 'product', item.get('id') or item['name']), dict(name=item['name'].partition(' – ')[0], image=item.get('image'), qty=0, taka=0))
                    line['qty'] += item['qty']
                    line['taka'] += item['qty'] * item['price']
        by_day = {d: [0, 0] for d in chart_days}
        for o, d in orders:
            if d in by_day:
                by_day[d][0] += o.goods - (o.discount or 0)
                by_day[d][1] += 1
        return page('dashboard', period=chosen, periods=[(k, v[0]) for k, v in periods.items()], title=title, now=numbers(first, last),
                    before=numbers(before_first, before_last), before_name=before_name,
                    best=sorted(sold.values(), key=lambda s: (-s['qty'], -s['taka']))[:8],
                    chart=[dict(day=d.strftime('%d %b').lstrip('0'), sales=round(s), orders=n) for d, (s, n) in by_day.items()],
                    latest=Order.query.order_by(Order.created_at.desc()).limit(5).all())

    # ── Orders ────────────────────────────────────────────────────

    @app.route('/admin/orders')
    @admin_required
    def admin_orders():
        counts = dict(db.session.query(Order.status, db.func.count(Order.id)).group_by(Order.status).all())
        search = request.args.get('q', '').strip()
        status = request.args.get('status', 'pending' if counts.get('pending') else 'all')
        q = Order.query
        if search:
            status = 'all'
            digits = shop.clean_phone(search) or re.sub(r'\D', '', search)
            finds = [Order.customer_name.ilike(f'%{search}%')]
            if digits:
                finds.append(Order.customer_phone.contains(digits))
                if len(digits) < 8:
                    finds.append(Order.id == int(digits))
            q = q.filter(db.or_(*finds))
        elif status in STATUSES:
            q = q.filter_by(status=status)
        shown = max(1, request.args.get('page', 1, type=int)) * PER_PAGE
        orders = q.order_by(Order.created_at.desc()).limit(shown + 1).all()
        return page('orders', orders=orders[:shown], more=len(orders) > shown, next_page=shown // PER_PAGE + 1, status=status, counts=counts,
                    total=sum(counts.values()), search=search)

    @app.route('/admin/orders/<int:oid>')
    @admin_required
    def admin_order_detail(oid):
        order = Order.query.get_or_404(oid)
        earlier = Order.query.filter(Order.customer_phone == order.customer_phone, Order.id != oid).order_by(Order.created_at.desc()).limit(10).all()
        return page('order_detail', order=order, earlier=earlier)

    @app.route('/admin/orders/<int:oid>/edit', methods=['GET', 'POST'])
    @admin_required
    def admin_edit_order(oid):
        order = Order.query.get_or_404(oid)
        if request.method == 'POST':
            here = url_for('admin_edit_order', oid=oid)
            items = []
            for i in json_list(request.form.get('items')):
                try:
                    qty, price = int(i['qty']), float(i['price'])
                    if 1 <= qty <= 1000 and 0 <= price < 1000000:
                        items.append(dict(id=int(i['id']), name=str(i['name'])[:300], price=price, image=str(i.get('image') or ''),
                                          cat=str(i.get('cat') or ''), type='bundle' if i.get('type') == 'bundle' else 'product', qty=qty))
                except (KeyError, TypeError, ValueError):
                    pass
            charges, discount = number(request.form.get('charges')), number(request.form.get('discount') or 0)
            phone = shop.clean_phone(request.form.get('customer_phone'))
            if not items:
                return wrong('An order needs at least one product.', here, 'lines')
            if charges is None or discount is None:
                return wrong('Type a number here. Use 0 for none.', here, 'charges' if charges is None else 'discount')
            if not phone and request.form.get('customer_phone', '').strip() != order.customer_phone:
                return wrong('That mobile number does not look right. It has 11 digits and starts with 01.', here, 'customer_phone')
            if not request.form.get('customer_name', '').strip() or not request.form.get('address', '').strip():
                return wrong('This cannot be empty.', here, 'address' if request.form.get('customer_name', '').strip() else 'customer_name')
            order.items_json = json.dumps(items)
            goods = sum(i['price'] * i['qty'] for i in items)
            order.discount = min(discount, goods)
            order.total = goods - order.discount + charges
            for field, longest in (('customer_name', 200), ('customer_email', 200), ('address', 1000), ('city', 100), ('notes', 2000)):
                setattr(order, field, request.form.get(field, '').strip()[:longest])
            order.customer_phone = phone or order.customer_phone
            db.session.commit()
            return done('Order saved.', url_for('admin_order_detail', oid=oid))
        options = []
        for p in Product.query.options(selectinload(Product.variants), selectinload(Product.category)).filter_by(in_stock=True).order_by(Product.name).all():
            for name, price in [(f'{p.name} – {v.label.strip()}', v.price) for v in p.variants if v.in_stock] or [(p.name, p.price)]:
                options.append(dict(id=p.id, type='product', name=name, price=price, image=image_url(p.image), cat=p.category.name))
        for b in Bundle.query.filter_by(in_stock=True).order_by(Bundle.name).all():
            options.append(dict(id=b.id, type='bundle', name=b.name, price=b.price, image=image_url(b.image), cat='Bundle'))
        return page('order_edit', order=order, options=options)

    @app.route('/admin/orders/<int:oid>/status', methods=['POST'])
    @admin_required
    def admin_update_order_status(oid):
        order = Order.query.get_or_404(oid)
        status = request.form.get('status')
        back = url_for('admin_order_detail', oid=oid)
        if status not in STATUSES:
            return wrong('That is not an order status.', back)
        old, order.status = order.status, status
        db.session.commit()
        return done(f'Order #{oid} moved to {STATUSES[status]}.', back, status=status, before=old,
                    waiting=Order.query.filter_by(status='pending').count())

    @app.route('/admin/orders/<int:oid>/delete', methods=['POST'])
    @admin_required
    def admin_delete_order(oid):
        order = Order.query.get_or_404(oid)
        if order.status != 'cancelled':
            return wrong('Cancel the order first. Only cancelled orders can be deleted.', url_for('admin_order_detail', oid=oid))
        db.session.delete(order)
        db.session.commit()
        return done(f'Order #{oid} deleted.', url_for('admin_orders'), go=url_for('admin_orders'))

    # ── Products ──────────────────────────────────────────────────

    def catalog():
        return Product.query.options(selectinload(Product.variants), selectinload(Product.category)).order_by(Product.name).all()

    def picker_products(only_shown=False):
        """What the product pickers in the forms can choose from."""
        return [dict(id=p.id, name=p.name, bn=storefront.bn_name(p.name), price=p.full_price, image=shop.sized_image_url(p.image, 100), shown=p.in_stock)
                for p in catalog() if p.in_stock or not only_shown]

    @app.route('/admin/products')
    @admin_required
    def admin_products():
        products = sorted(catalog(), key=lambda p: (not p.in_stock, p.name.lower()))
        return page('products', products=products, categories=Category.query.order_by(Category.sort_order).all())

    @app.route('/admin/products/<int:pid>/quick', methods=['POST'])
    @admin_required
    def admin_quick_product(pid):
        """Shown or hidden, out of stock or not, and the price, straight from the list."""
        product, back = Product.query.get_or_404(pid), url_for('admin_products')
        if 'in_stock' in request.form:
            product.in_stock = request.form['in_stock'] == '1'
            says = f'{product.name} is {"on the website" if product.in_stock else "hidden from the website"}.'
        elif 'sold_out' in request.form:
            set_sold_out(product, request.form['sold_out'] == '1')
            says = f'{product.name} is {"out of stock now. Nobody can order it" if product.sold_out else "back in stock"}.'
        else:
            price = number(request.form.get('price'), 1)
            if price is None:
                return wrong('Type the price as a number.', back)
            if product.variants:
                return wrong('This product has more than one size. Open it to change the prices.', back)
            product.price = price
            says = f'{product.name}: {round(price):,} taka.'
        db.session.commit()
        refresh_sets(pid)
        return done(says, back)

    def set_sold_out(product, on):
        ids = shop.sold_out_ids() - {product.id} | ({product.id} if on else set())
        save_setting('sold_out', json.dumps(sorted(ids)))
        shop.g.json_settings['sold_out'] = sorted(ids)

    def refresh_sets(pid):
        """What the products in a set cost one by one."""
        for b in Bundle.query.join(BundleItem).filter(BundleItem.product_id == pid).all():
            b.original_price = sum(i.product.full_price * i.quantity for i in b.items)
        db.session.commit()

    def set_own(product, bn, concerns):
        """A product's or set's Bangla name and what it is good for. Only what differs from the built-in list is kept."""
        key = storefront.key(product.name)
        own = dict(shop.json_setting('product_own', {}))
        built_in = storefront.BY_KEY.get(key) or storefront.SETS_BY_KEY.get(key, {})
        mine = {}
        if bn != built_in.get('bn', ''):
            mine['bn'] = bn
        if concerns is not None and set(concerns) != {c['slug'] for c in storefront.CONCERNS_BY_PRODUCT.get(key, [])}:
            mine['concerns'] = concerns
        own.pop(key, None)
        if mine:
            own[key] = mine
        save_setting('product_own', json.dumps(own, ensure_ascii=False))

    def read_product(product):
        """Fill the product from the form. Returns what is wrong and in which box, if anything."""
        name = ' '.join(request.form.get('name', '').split())[:200]
        category = db.session.get(Category, request.form.get('category_id', type=int) or 0)
        if not name:
            return 'Give the product a name.', 'name'
        sizes = []
        for s in json_list(request.form.get('sizes')):
            price, old = number(s.get('price'), 1), number(s.get('old'), 1)
            label = ' '.join(str(s.get('label') or '').split())[:50]
            if price is None:
                return f'Type a price for {label or "the product"}.', 'sizes'
            sizes.append(dict(label=label, price=price, old=old if old and old > price else None, on=bool(s.get('on')), main=bool(s.get('main'))))
        if not sizes:
            return 'Type a price.', 'sizes'
        if not category:
            return 'Choose a category.', 'category_id'
        if len(sizes) > 1 and (not all(s['label'] for s in sizes) or len({s['label'].lower() for s in sizes}) < len(sizes)):
            return 'Give every size its own name, such as 50g or 100ml.', 'sizes'
        twin = Product.query.filter(db.func.lower(Product.name) == name.lower(), Product.id != product.id).first() if product.id else \
            Product.query.filter(db.func.lower(Product.name) == name.lower()).first()
        if twin:
            return f'There is already a product called {twin.name}.', 'name'

        old_key = storefront.key(product.name) if product.name else ''
        raw_key = re.sub(r'[^a-z0-9]+', '', name.lower())
        if old_key in storefront.BY_KEY and storefront.key(name) != old_key and raw_key not in storefront.BY_KEY:
            # Its Bangla name, skin concerns and search words stay with it under the new name.
            names = dict(shop.json_setting('product_renamed', {}), **{raw_key: old_key})
            save_setting('product_renamed', json.dumps(names))
            shop.g.json_settings['product_renamed'] = names
        product.name, product.category_id = name, category.id
        product.short_description = request.form.get('short_description', '').strip()[:300]
        product.description = request.form.get('description', '').strip()
        product.ingredients = request.form.get('ingredients', '').strip()
        product.in_stock = request.form.get('in_stock') == '1'
        main = next((s for s in sizes if s['main']), sizes[0])
        product.price, product.original_price = main['price'], main['old']
        if len(sizes) == 1:
            product.weight, product.variants = main['label'], []
        else:
            have = {v.label: v for v in product.variants}
            product.weight, kept = '', []
            for i, s in enumerate(sizes):
                v = have.get(s['label']) or ProductVariant(label=s['label'])
                v.price, v.original_price, v.in_stock, v.sort_order = s['price'], s['old'], s['on'], i
                kept.append(v)
            product.variants = kept
        photos = [str(p)[:500] for p in json_list(request.form.get('photos')) if p][:8]
        for old in {product.image, *(i.image_url for i in product.images)} - set(photos):
            throw_away(old)
        product.image = photos[0] if photos else ''
        if photos != [i.image_url for i in product.images]:
            product.images = [ProductImage(image_url=p, sort_order=i, is_primary=i == 0) for i, p in enumerate(photos)] if len(photos) > 1 else []
        db.session.add(product)
        db.session.flush()
        set_sold_out(product, request.form.get('sold_out') == '1')
        ProductFAQ.query.filter_by(product_id=product.id).delete()
        for i, f in enumerate(json_list(request.form.get('faqs'))):
            question, answer = str(f.get('q') or '').strip()[:400], str(f.get('a') or '').strip()
            if question and answer:
                db.session.add(ProductFAQ(product_id=product.id, question=question, answer=answer, sort_order=i))
        known = {c['slug'] for c in storefront.CONCERNS}
        set_own(product, ' '.join(request.form.get('bn', '').split())[:200], [c for c in request.form.getlist('concerns') if c in known])
        return ''

    def product_form(product):
        if request.method == 'POST':
            new = product.id is None
            with db.session.no_autoflush:
                problem = read_product(product)
            if problem:
                db.session.rollback()
                return wrong(problem[0], request.path, problem[1])
            db.session.commit()
            refresh_sets(product.id)
            here = url_for('admin_edit_product', pid=product.id)
            says = f'{product.name} saved.' if not new else f'{product.name} is in the shop now.' if product.in_stock else f'{product.name} added. It is hidden from the shop.'
            return done(says, here, go=here if new else None)
        faqs = ProductFAQ.query.filter_by(product_id=product.id).order_by(ProductFAQ.sort_order).all() if product.id else \
            [ProductFAQ(question=q, answer=a) for q, a in site_text.PRODUCT_FAQS]
        sizes = [dict(label=v.label, price=v.full_price, old=v.old_price, on=v.in_stock, main=v.full_price == product.full_price) for v in product.variants] or \
            [dict(label=product.weight or '', price=product.full_price or '', old=product.old_price, on=True, main=True)]
        return page('product_form', product=product, sizes=sizes, own_english=shop.product_text.in_english(product.name, product.description, shop.product_text.description) != product.description, faqs=[dict(q=f.question, a=f.answer) for f in faqs],
                    photos=[i.image_url for i in sorted(product.images, key=lambda i: not i.is_primary)] or ([product.image] if product.image else []),
                    categories=Category.query.order_by(Category.sort_order).all(),
                    bn=storefront.bn_name(product.name) if product.name else '',
                    concerns={c['slug'] for c in storefront.concerns_for(product.name)} if product.name else set(),
                    in_set=Bundle.query.join(BundleItem).filter(BundleItem.product_id == product.id).first() if product.id else None)

    @app.route('/admin/products/add', methods=['GET', 'POST'])
    @admin_required
    def admin_add_product():
        return product_form(Product(in_stock=True, image='', name='', description=''))

    @app.route('/admin/products/edit/<int:pid>', methods=['GET', 'POST'])
    @admin_required
    def admin_edit_product(pid):
        return product_form(Product.query.get_or_404(pid))

    @app.route('/admin/products/delete/<int:pid>', methods=['POST'])
    @admin_required
    def admin_delete_product(pid):
        product = Product.query.get_or_404(pid)
        used = Bundle.query.join(BundleItem).filter(BundleItem.product_id == pid).first()
        if used:
            return wrong(f'{product.name} is part of the set {used.name}. Take it out of the set first, or hide it from the website.',
                         url_for('admin_edit_product', pid=pid))
        Review.query.filter_by(product_id=pid).delete()
        ProductFAQ.query.filter_by(product_id=pid).delete()
        for picture in {product.image, *(i.image_url for i in product.images)}:
            throw_away(picture)
        name = product.name
        product.linked_ingredients = []
        db.session.delete(product)
        db.session.commit()
        return done(f'{name} deleted.', url_for('admin_products'), go=url_for('admin_products'))

    # ── Sets ──────────────────────────────────────────────────────

    @app.route('/admin/bundles')
    @admin_required
    def admin_bundles():
        bundles = Bundle.query.options(selectinload(Bundle.items).selectinload(BundleItem.product)).order_by(Bundle.in_stock.desc(), Bundle.id).all()
        return page('bundles', bundles=bundles)

    @app.route('/admin/bundles/<int:bid>/quick', methods=['POST'])
    @admin_required
    def admin_quick_bundle(bid):
        bundle = Bundle.query.get_or_404(bid)
        bundle.in_stock = request.form.get('in_stock') == '1'
        if bundle.in_stock and not bundle.items:
            db.session.rollback()
            return wrong('This set has no products in it. Open it and add them first.', url_for('admin_bundles'))
        db.session.commit()
        return done(f'{bundle.name} is {"on the website" if bundle.in_stock else "hidden from the website"}.', url_for('admin_bundles'))

    def bundle_form(bundle):
        if request.method == 'POST':
            new = bundle.id is None
            items = []
            for i in json_list(request.form.get('items')):
                product = db.session.get(Product, i.get('id') or 0)
                qty = number(i.get('qty'), 1, 100)
                if product and qty:
                    items.append((product, int(qty)))
            name, price = ' '.join(request.form.get('name', '').split())[:200], number(request.form.get('price'), 1)
            if not name or not items or price is None:
                return wrong(*(('Give the set a name.', request.path, 'name') if not name else ('Add the products in this set.', request.path, 'items') if not items
                               else ('Type the price of the whole set.', request.path, 'price')))
            photo = request.form.get('image', '').strip()
            throw_away(bundle.image, photo)
            bundle.name, bundle.price, bundle.image = name, price, photo
            bundle.original_price = sum(p.full_price * qty for p, qty in items)
            bundle.description = request.form.get('description', '').strip()
            bundle.in_stock, bundle.featured = request.form.get('in_stock') == '1', request.form.get('featured') == '1'
            if new:
                bundle.is_deal = False
                db.session.add(bundle)
            bundle.items = [BundleItem(product_id=p.id, quantity=qty) for p, qty in items]
            set_own(bundle, ' '.join(request.form.get('bn', '').split())[:200], None)
            db.session.commit()
            return done(f'{name} {"added" if new else "saved"}.', url_for('admin_bundles'), go=url_for('admin_bundles') if new else None)
        return page('bundle_form', bundle=bundle, bn=storefront.bn_name(bundle.name), products=picker_products(), items=[dict(id=i.product_id, qty=i.quantity) for i in bundle.items])

    @app.route('/admin/bundles/add', methods=['GET', 'POST'])
    @admin_required
    def admin_add_bundle():
        return bundle_form(Bundle(name='', in_stock=True, featured=True, image='', description=''))

    @app.route('/admin/bundles/edit/<int:bid>', methods=['GET', 'POST'])
    @admin_required
    def admin_edit_bundle(bid):
        return bundle_form(Bundle.query.get_or_404(bid))

    @app.route('/admin/bundles/delete/<int:bid>', methods=['POST'])
    @admin_required
    def admin_delete_bundle(bid):
        bundle = Bundle.query.get_or_404(bid)
        name = bundle.name
        throw_away(bundle.image)
        db.session.delete(bundle)
        db.session.commit()
        return done(f'{name} deleted.', url_for('admin_bundles'), go=url_for('admin_bundles'))

    # ── Categories ────────────────────────────────────────────────

    @app.route('/admin/categories')
    @admin_required
    def admin_categories():
        counts = dict(db.session.query(Product.category_id, db.func.count(Product.id)).filter_by(in_stock=True).group_by(Product.category_id).all())
        all_counts = dict(db.session.query(Product.category_id, db.func.count(Product.id)).group_by(Product.category_id).all())
        return page('categories', category_bn=shop.category_bn, categories=Category.query.order_by(Category.sort_order).all(), counts=counts, all_counts=all_counts)

    @app.route('/admin/categories/add', methods=['POST'])
    @admin_required
    def admin_add_category():
        name = ' '.join(request.form.get('name', '').split())[:100]
        slug = shop._slugify(name.replace('&', 'and'))
        if not slug:
            return wrong('Type the name in English letters.', url_for('admin_categories'))
        if Category.query.filter(db.or_(Category.slug == slug, Category.name == name)).first():
            return wrong('There is already a category with that name.', url_for('admin_categories'))
        bn = ' '.join(request.form.get('bn', '').split())[:100]
        if bn:
            save_setting('category_bn', json.dumps(dict(shop.json_setting('category_bn', {}), **{slug: bn}), ensure_ascii=False))
        db.session.add(Category(name=name, slug=slug, icon='', sort_order=(db.session.query(db.func.max(Category.sort_order)).scalar() or 0) + 1))
        db.session.commit()
        return done(f'{name} added. It shows on the website once it has a product.', url_for('admin_categories'))

    @app.route('/admin/categories/<int:cid>', methods=['POST'])
    @admin_required
    def admin_rename_category(cid):
        category, name = Category.query.get_or_404(cid), ' '.join(request.form.get('name', '').split())[:100]
        if not name:
            return wrong('The name cannot be empty.', url_for('admin_categories'))
        if Category.query.filter(Category.name == name, Category.id != cid).first():
            return wrong('There is already a category with that name.', url_for('admin_categories'))
        category.name = name  # its address stays, so that links from Google keep working
        save_setting('category_bn', json.dumps(dict(shop.json_setting('category_bn', {}), **{category.slug: ' '.join(request.form.get('bn', '').split())[:100]}), ensure_ascii=False))
        db.session.commit()
        return done(f'{name} saved.', url_for('admin_categories'), go=url_for('admin_categories'))

    @app.route('/admin/categories/order', methods=['POST'])
    @admin_required
    def admin_order_categories():
        chosen = ids(request.form.get('order'))
        for c in Category.query.all():
            if c.id in chosen:
                c.sort_order = chosen.index(c.id) + 1
        db.session.commit()
        return done('Order saved.', url_for('admin_categories'))

    @app.route('/admin/categories/delete/<int:cid>', methods=['POST'])
    @admin_required
    def admin_delete_category(cid):
        category = Category.query.get_or_404(cid)
        if category.products:
            return wrong('Move its products to another category first.', url_for('admin_categories'))
        name = category.name
        db.session.delete(category)
        db.session.commit()
        return done(f'{name} deleted.', url_for('admin_categories'), go=url_for('admin_categories'))

    # ── Website ───────────────────────────────────────────────────

    @app.route('/admin/website')
    @app.route('/admin/site-settings/general')
    @admin_required
    def admin_website():
        return page('website')

    @app.route('/admin/website/home', methods=['GET', 'POST'])
    @admin_required
    def admin_home_page():
        groups = [(slug, en) for slug, _, en in storefront.CONCERN_GROUPS]
        shown = [p for p in catalog() if p.in_stock]
        if request.method == 'POST':
            best = ids(request.form.get('best'))[:8]
            if not best:
                return wrong('Choose at least one best seller.', request.path, 'best')
            save_setting('home_picks', json.dumps(best))
            for p in Product.query.all():
                p.featured = p.id in best
            save_setting('hero_picks', json.dumps({slug: ids(request.form.get(f'top_{slug}'))[:3] for slug, _ in groups}))
            for slug, _ in groups:
                photo = request.form.get(f'photo_{slug}', '').strip()
                throw_away(get_setting(f'hero_photo_{slug}'), photo)
                save_setting(f'hero_photo_{slug}', photo)
            db.session.commit()
            return done('Home page saved.', request.path)
        return page('home_page', products=picker_products(only_shown=True), groups=groups, best=[p.id for p in shop.best_sellers(shown)][:8],
                    top={slug: [p.id for p in chosen] for slug, chosen in shop.top_products(shown).items()},
                    built_in={'hair': 'range_b', 'face': 'range_a', 'body': 'soaps'})

    def link_choices():
        """Pages of the shop a banner can lead to."""
        links = [('/shop', 'All products'), ('/sets', 'All sets')]
        links += [(f'/shop?category={c.slug}', c.name) for c in shop.filled_sections()['menu']]
        links += [(f"/shop?concern={c['slug']}", f"For: {c['en']}") for c in storefront.CONCERNS]
        links += [(f'/product/{p.id}', p.name) for p in catalog() if p.in_stock]
        return links + [(f'/bundle/{b.id}', b.name) for b in Bundle.query.filter_by(in_stock=True).order_by(Bundle.name).all()]

    @app.route('/admin/website/banners', methods=['GET', 'POST'])
    @admin_required
    def admin_banners():
        if request.method == 'POST':
            for n in BANNERS:
                link = request.form.get(f'hero_button_link{n}', '').strip()
                if link and not re.match(r'(/(?!/)|https://)', link):
                    return wrong('A link starts with / for a page of the shop, or with https:// for another website.', request.path, f'hero_button_link{n}')
            for n in BANNERS:
                throw_away(get_setting(f'hero_image_url{n}'), request.form.get(f'hero_image_url{n}', '').strip())
                for key in [f'hero_{f}{n}' for f in BANNER_FIELDS] + [f'hero_headline{n}_en', f'hero_subheadline{n}_en']:
                    save_setting(key, request.form.get(key, '').strip()[:500])
            db.session.commit()
            return done('Banners saved.', request.path)
        return page('banners', banners=BANNERS, links=link_choices())

    @app.route('/admin/website/announcement', methods=['GET', 'POST'])
    @admin_required
    def admin_announcement():
        if request.method == 'POST':
            for key in ('announcement_text', 'announcement_en'):
                save_setting(key, request.form.get(key, '').strip()[:200])
            save_setting('announcement_active', '1' if request.form.get('announcement_active') == '1' else '0')
            db.session.commit()
            return done('Message saved.', request.path)
        stored = get_setting('announcement_text')
        return page('announcement', text=site_text.local(stored, 'bn'), english=get_setting('announcement_en') or site_text.local(stored, 'en'))

    @app.route('/admin/website/charges', methods=['GET', 'POST'])
    @admin_required
    def admin_charges():
        if request.method == 'POST':
            values = {key: number(request.form.get(key), 0, 20 if unit == '%' else 2000) for key, _, unit in CHARGE_NAMES}
            for key, name, unit in CHARGE_NAMES:
                if values[key] is None:
                    return wrong(f'{name}: type a number{" up to 20" if unit == "%" else ""}. Use 0 for no charge.', request.path, key)
            for key, value in values.items():
                save_setting(key, str(int(value) if value == int(value) else value))
            db.session.commit()
            return done('Charges saved.', request.path)
        return page('charges', names=CHARGE_NAMES, values={key: shop.charge(key) for key, _, _ in CHARGE_NAMES})

    @app.route('/admin/website/links', methods=['GET', 'POST'])
    @admin_required
    def admin_links():
        if request.method == 'POST':
            for key, name, _ in LINKS:
                value = request.form.get(key, '').strip()
                if value and not value.startswith('https://'):
                    return wrong('A link starts with https://. Copy it from the top of your browser.', request.path, key)
            for key, _, _ in LINKS + CODES:
                save_setting(key, request.form.get(key, '').strip()[:300])
            logo = request.form.get('logo_url', '').strip()
            throw_away(get_setting('logo_url'), logo)
            save_setting('logo_url', logo)
            db.session.commit()
            return done('Saved.', request.path)
        return page('links', links=LINKS, codes=CODES)

    @app.route('/admin/pages')
    @admin_required
    def admin_pages():
        return page('pages', pages={p.slug: p for p in Page.query.all()}, page_slugs=shop.PAGE_SLUGS)

    @app.route('/admin/pages/<slug>', methods=['GET', 'POST'])
    @admin_required
    def admin_edit_page(slug):
        p = Page.query.get_or_404(slug)
        if request.method == 'POST':
            p.title = request.form.get('title', '').strip()[:200] or p.title
            p.body = request.form.get('body', '').strip()
            p.updated_at = datetime.utcnow()
            db.session.commit()
            return done(f'{p.title} saved.', url_for('admin_pages'))
        return page('page_form', page=p, own_english=site_text.page_body(slug, p.body, 'en') != p.body)

    @app.route('/admin/blog')
    @admin_required
    def admin_blog():
        return page('blog', posts=BlogPost.query.order_by(BlogPost.created_at.desc()).all())

    def blog_form(post):
        if request.method == 'POST':
            new, title = post.id is None, request.form.get('title', '').strip()[:300]
            if not title:
                return wrong('Give the post a title.', request.path, 'title')
            if title != post.title:
                post.slug = shop._unique_blog_slug(title, exclude_id=post.id) or f'post-{secrets.token_hex(3)}'
            photo = request.form.get('cover_image', '').strip()
            throw_away(post.cover_image, photo)
            post.title, post.cover_image, post.body = title, photo, request.form.get('body', '').strip()
            post.published = request.form.get('published') == '1'
            db.session.add(post)
            db.session.commit()
            return done(f'Post {"published" if post.published else "saved, not published yet"}.', url_for('admin_blog'), go=url_for('admin_blog') if new else None)
        return page('blog_form', post=post)

    @app.route('/admin/blog/add', methods=['GET', 'POST'])
    @admin_required
    def admin_add_blog_post():
        return blog_form(BlogPost(title='', body='', cover_image='', published=True))

    @app.route('/admin/blog/edit/<int:post_id>', methods=['GET', 'POST'])
    @admin_required
    def admin_edit_blog_post(post_id):
        return blog_form(BlogPost.query.get_or_404(post_id))

    @app.route('/admin/blog/delete/<int:post_id>', methods=['POST'])
    @admin_required
    def admin_delete_blog_post(post_id):
        post = BlogPost.query.get_or_404(post_id)
        throw_away(post.cover_image)
        db.session.delete(post)
        db.session.commit()
        return done('Post deleted.', url_for('admin_blog'), go=url_for('admin_blog'))

    @app.route('/admin/upload', methods=['POST'])
    @admin_required
    def admin_upload():
        """One picture, already made smaller by admin.js. The form then saves its address."""
        f = request.files.get('image')
        ending = {'image/webp': 'webp', 'image/jpeg': 'jpg', 'image/png': 'png'}.get(f.mimetype if f else '')
        if not ending:
            return jsonify(ok=False, says='Choose a JPG, PNG or WebP picture.')
        f.filename = f'{shop._slugify(request.form.get("name", ""))[:40] or "picture"}-{secrets.token_hex(4)}.{ending}'
        url = shop.save_uploaded_image(f)
        return jsonify(ok=True, url=url, shown=image_url(url)) if url else jsonify(ok=False, says='The picture could not be saved. Please try again.')

    # ── Offers ────────────────────────────────────────────────────

    @app.route('/admin/offers')
    @admin_required
    def admin_offers():
        rank = {'on': 0, 'waiting': 1, 'off': 2, 'over': 3}
        coupons = sorted(Coupon.query.order_by(Coupon.id.desc()).all(), key=lambda c: rank[c.state])
        results = {code: (n, off) for code, n, off in db.session.query(Order.coupon, db.func.count(Order.id), db.func.sum(Order.discount)).filter(
            Order.coupon != '', Order.status != 'cancelled').group_by(Order.coupon).all()}
        return page('offers', sales=sorted(Sale.query.order_by(Sale.id.desc()).all(), key=lambda s: rank[s.state]), coupons=coupons, results=results)

    def dates():
        starts, ends = day(request.form.get('starts')), day(request.form.get('ends'))
        return starts, ends, ('The last day is before the first day.', 'ends') if starts and ends and ends < starts else ('', '')

    def sale_form(sale):
        if request.method == 'POST':
            name, percent = request.form.get('name', '').strip()[:100], number(request.form.get('percent'), 1, 80)
            starts, ends, (problem, field) = dates()
            chosen = None if request.form.get('what') == 'all' else ids(request.form.get('products'))
            if percent is None or percent != int(percent):
                problem, field = 'The discount is a whole number from 1 to 80.', 'percent'
            elif chosen == []:
                problem, field = 'Choose the products, or put everything on sale.', 'products'
            if problem:
                return wrong(problem, request.path, field)
            new = sale.id is None
            sale.name, sale.percent, sale.starts, sale.ends = name or 'Sale', int(percent), starts, ends
            sale.products, sale.active = '' if chosen is None else json.dumps(chosen), request.form.get('active') == '1'
            db.session.add(sale)
            db.session.commit()
            return done(f'{sale.name} saved.', url_for('admin_offers'), go=url_for('admin_offers') if new else None)
        return page('sale_form', sale=sale, products=picker_products(only_shown=True))

    @app.route('/admin/offers/sale/add', methods=['GET', 'POST'])
    @admin_required
    def admin_add_sale():
        return sale_form(Sale(name='', active=True, products='[]', starts=offers.today()))

    @app.route('/admin/offers/sale/<int:sid>', methods=['GET', 'POST'])
    @admin_required
    def admin_edit_sale(sid):
        return sale_form(Sale.query.get_or_404(sid))

    def coupon_form(coupon):
        if request.method == 'POST':
            code, kind = offers.tidy(request.form.get('code')), request.form.get('kind')
            amount = number(request.form.get('amount'), 1, 80 if kind == 'percent' else 100000)
            minimum, most = number(request.form.get('minimum') or 0), number(request.form.get('most_uses') or 0)
            starts, ends, (problem, field) = dates()
            twin = Coupon.query.filter_by(code=code).first()
            if not re.fullmatch(r'[A-Z0-9-]{3,20}', code):
                problem, field = 'The code needs 3 to 20 English letters or numbers, such as EID10.', 'code'
            elif twin and twin.id != coupon.id:
                problem, field = 'There is already a coupon with that code.', 'code'
            elif amount is None or amount != int(amount):
                problem, field = 'The discount is a whole number' + (' from 1 to 80.' if kind == 'percent' else ' in taka.'), 'amount'
            elif minimum is None or most is None:
                problem, field = 'Type a number here. Use 0 for no limit.', 'minimum' if minimum is None else 'most_uses'
            if problem:
                return wrong(problem, request.path, field)
            new = coupon.id is None
            coupon.code, coupon.starts, coupon.ends = code, starts, ends
            coupon.percent, coupon.taka = (int(amount), 0) if kind == 'percent' else (0, int(amount))
            coupon.minimum, coupon.most_uses = int(minimum), int(most)
            coupon.once, coupon.active = request.form.get('once') == '1', request.form.get('active') == '1'
            db.session.add(coupon)
            db.session.commit()
            return done(f'{code} saved.', url_for('admin_offers'), go=url_for('admin_offers') if new else None)
        return page('coupon_form', coupon=coupon)

    @app.route('/admin/offers/coupon/add', methods=['GET', 'POST'])
    @admin_required
    def admin_add_coupon():
        return coupon_form(Coupon(code='', percent=10, taka=0, minimum=0, most_uses=0, once=True, active=True, starts=offers.today()))

    @app.route('/admin/offers/coupon/<int:cid>', methods=['GET', 'POST'])
    @admin_required
    def admin_edit_coupon(cid):
        return coupon_form(Coupon.query.get_or_404(cid))

    @app.route('/admin/offers/<kind>/<int:oid>/<what>', methods=['POST'])
    @admin_required
    def admin_change_offer(kind, oid, what):
        offer = {'sale': Sale, 'coupon': Coupon}.get(kind, Sale).query.get_or_404(oid)
        name = offer.name if kind == 'sale' else offer.code
        if what == 'delete':
            db.session.delete(offer)
            says = f'{name} deleted.'
        else:
            offer.active = request.form.get('active') == '1'
            says = f'{name} is {"on" if offer.active else "off"}.'
        db.session.commit()
        return done(says, url_for('admin_offers'), go=url_for('admin_offers') if what == 'delete' else None)

    # ── Reviews ───────────────────────────────────────────────────

    @app.route('/admin/reviews')
    @admin_required
    def admin_reviews():
        reviews = Review.query.options(selectinload(Review.product)).order_by(Review.approved, Review.created_at.desc()).all()
        return page('reviews', reviews=reviews)

    @app.route('/admin/reviews/<int:rid>/approve', methods=['POST'])
    @admin_required
    def admin_approve_review(rid):
        review = Review.query.get_or_404(rid)
        review.approved = request.form.get('on') == '1' if 'on' in request.form else not review.approved
        db.session.commit()
        return done('The review is on the website.' if review.approved else 'The review is hidden.', url_for('admin_reviews'))

    @app.route('/admin/reviews/<int:rid>/delete', methods=['POST'])
    @admin_required
    def admin_delete_review(rid):
        db.session.delete(Review.query.get_or_404(rid))
        db.session.commit()
        return done('Review deleted.', url_for('admin_reviews'), gone=True)

    @app.route('/admin/reviews/photos', methods=['GET', 'POST'])
    @admin_required
    def admin_review_photos():
        posts = shop.customer_posts(everything=True)
        if request.method == 'POST':
            new = {}
            for kind in ('reviews', 'parcels'):
                new[kind] = [dict(img=str(p['img'])[:500], name=str(p.get('name') or '').strip()[:100], text=str(p.get('text') or '').strip()[:1000],
                                  about=[str(a)[:100] for a in p.get('about') or []][:5], off=bool(p.get('off')))
                             for p in json_list(request.form.get(kind)) if isinstance(p, dict) and p.get('img')]
            kept = {p['img'] for kind in new.values() for p in kind}
            for kind in posts.values():
                for p in kind:
                    if p['img'] not in kept:
                        throw_away(p['img'])
            save_setting('customer_posts', json.dumps(new, ensure_ascii=False))
            db.session.commit()
            return done('Customer photos saved.', request.path)
        names = [p.name for p in catalog() if p.in_stock]
        return page('review_photos', posts={kind: [dict(p, src=shop.post_picture(p['img'])) for p in posts.get(kind, [])] for kind in ('reviews', 'parcels')},
                    about=[(c.slug, f'Any {c.name.lower()} product') for c in shop.filled_sections()['menu']] + [(n, n) for n in names])

    @app.route('/admin/testimonials')
    @admin_required
    def admin_testimonials():
        return page('testimonials', items=Testimonial.query.order_by(Testimonial.created_at.desc()).all())

    @app.route('/admin/testimonials/<int:tid>', methods=['POST'])
    @admin_required
    def admin_toggle_testimonial(tid):
        t = Testimonial.query.get_or_404(tid)
        t.active = request.form.get('on') == '1'
        db.session.commit()
        return done('The quote is on the website.' if t.active else 'The quote is hidden.', url_for('admin_testimonials'))

    @app.route('/admin/help')
    @admin_required
    def admin_help():
        return page('help', delivery=shop.charge('fee_dhaka'))

    # ── Settings ──────────────────────────────────────────────────

    @app.route('/admin/settings', methods=['GET', 'POST'])
    @admin_required
    def admin_settings():
        shortest = shop.MIN_ADMIN_PASSWORD_LENGTH
        if request.method == 'POST':
            new = request.form.get('new_password', '').strip()
            if not shop.check_admin_password(request.form.get('current_password', '')):
                flash('Current password is wrong. Nothing was changed.', 'error')
            elif len(new) < shortest:
                flash(f'The new password needs at least {shortest} characters.', 'error')
            elif new != request.form.get('confirm_password', '').strip():
                flash('The two new passwords are not the same.', 'error')
            else:
                save_setting('admin_password_hash', generate_password_hash(new))
                save_setting('admin_password_env_hash', generate_password_hash(shop.ADMIN_PASSWORD))
                db.session.commit()
                flash('Password changed. Use the new one next time you log in.', 'success')
            return redirect(url_for('admin_settings'))
        return page('settings', min_password_length=shortest, has_backup=shop.CatalogBackup.query.with_entities(shop.CatalogBackup.name).first())

    @app.route('/admin/catalog-backup')
    @admin_required
    def admin_catalog_backup():
        """Download the newest backup."""
        saved = shop.CatalogBackup.query.order_by(shop.CatalogBackup.made_at.desc()).first_or_404()
        response = make_response(saved.data)
        response.mimetype = 'application/json'
        response.headers['Content-Disposition'] = f'attachment; filename="{saved.name}.json"'
        return response
