"""Admin > Insights: what visitors do in the shop and where they stop.

base.html and store.js send one small message per page to /count. A visitor is a random code kept in
their own browser. Names, phone numbers and addresses are never part of it.
"""
import json
import re
from datetime import datetime, timedelta

from flask import render_template, request, session

NAMES = {'page_view', 'view_item_list', 'view_item', 'add_to_cart', 'remove_from_cart', 'view_cart', 'begin_checkout',
         'checkout_step', 'checkout_prefilled', 'checkout_error', 'add_shipping_info', 'purchase', 'search', 'search_none',
         'contact', 'order_again', 'suggestion_added', 'language', 'install_tapped', 'app_installed', 'opened_as_app',
         'shown', 'error'}
ROBOT = re.compile(r'bot|crawl|spider|headless|lighthouse|facebookexternalhit|preview', re.I)
KEEP_DAYS = 400
STEPS = [('page_view', 'Came to the website'), ('view_item', 'Opened a product'), ('add_to_cart', 'Added to cart'),
         ('begin_checkout', 'Opened the order form'), ('add_shipping_info', 'Chose a delivery area'), ('purchase', 'Ordered')]
FIELDS = [('name', 'Name'), ('phone', 'Mobile number'), ('zone', 'Delivery area'), ('city', 'District'), ('address', 'Address')]


def source_name(host):
    host = (host or '').lower()
    for part, name in (('facebook', 'Facebook'), ('fb', 'Facebook'), ('instagram', 'Instagram'), ('messenger', 'Messenger'),
                       ('google', 'Google'), ('tiktok', 'TikTok'), ('youtube', 'YouTube'), ('chatgpt', 'ChatGPT')):
        if part in host:
            return name
    return {'direct': 'Direct or unknown', 'ig': 'Instagram', '': 'Direct or unknown'}.get(host, host[:40])


def setup(app, db, Order, admin_required):
    class VisitEvent(db.Model):
        __tablename__ = 'visit_events'
        id = db.Column(db.Integer, primary_key=True)
        at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
        visitor = db.Column(db.String(24), nullable=False)
        name = db.Column(db.String(30), nullable=False)
        item = db.Column(db.String(120), default='')
        source = db.Column(db.String(40), default='')

    with app.app_context():
        # Supabase has its own web address for every table. This closes it for this one; the shop still gets in.
        if db.engine.dialect.name == 'postgresql':
            VisitEvent.__table__.create(db.engine, checkfirst=True)
            with db.engine.begin() as connection:
                connection.execute(db.text('ALTER TABLE visit_events ENABLE ROW LEVEL SECURITY'))

    @app.route('/count', methods=['POST'])
    def count_visit():
        if app.config['TOO_MANY']('count', 400, 10) or ROBOT.search(request.user_agent.string or 'bot') or session.get('admin_logged_in') or (request.content_length or 0) > 20000:
            return '', 204
        try:
            sent = json.loads(request.get_data())
            visitor, events = str(sent['visitor']), sent['events'][:60]
            if not re.fullmatch(r'[a-z0-9]{6,24}', visitor):
                return '', 204
            source = source_name(str(sent.get('from', '')))
            rows = [dict(visitor=visitor, name=name, item=str(item).replace('\0', '')[:120], source=source, at=datetime.utcnow())
                    for name, item in events if name in NAMES]
        except (ValueError, KeyError, TypeError):
            return '', 204
        if rows:
            db.session.execute(db.insert(VisitEvent), rows)
            db.session.commit()
        return '', 204

    @app.route('/admin/insights')
    @admin_required
    def admin_insights():
        days = request.args.get('days', 28, type=int)
        days = days if days in (1, 7, 28, 90) else 28
        since = datetime.utcnow() - timedelta(days=days)
        E = VisitEvent
        E.query.filter(E.at < datetime.utcnow() - timedelta(days=KEEP_DAYS)).delete()
        db.session.commit()
        people = db.func.count(db.distinct(E.visitor))

        def top(name, limit=10):
            return db.session.query(E.item, people, db.func.count()).filter(E.at >= since, E.name == name, E.item != '') \
                             .group_by(E.item).order_by(people.desc(), db.func.count().desc()).limit(limit).all()

        reached = dict(db.session.query(E.name, people).filter(E.at >= since).group_by(E.name).all())
        # Someone who came back to a later step also did the earlier ones, perhaps before this period.
        n = [reached.get(key, 0) for key, _ in STEPS]
        funnel = [dict(label=label, people=n[i], share=round(100 * n[i] / n[0]) if n[0] else 0,
                       lost=max(0, n[i] - n[i + 1]) if i + 1 < len(n) else 0,
                       lost_share=round(100 * max(0, n[i] - n[i + 1]) / n[i]) if i + 1 < len(n) and n[i] else 0)
                  for i, (_, label) in enumerate(STEPS)]

        # People who opened the order form and did not order: the last thing they filled in.
        ordered = {v for v, in db.session.query(E.visitor).filter(E.at >= since, E.name == 'purchase').distinct()}
        filled = {}
        for visitor, name, item in db.session.query(E.visitor, E.name, E.item).filter(
                E.at >= since, E.name.in_(['begin_checkout', 'checkout_step', 'checkout_prefilled'])).distinct():
            if visitor not in ordered:
                filled.setdefault(visitor, set()).add(item if name == 'checkout_step' else name)
        order = [key for key, _ in FIELDS] + ['checkout_prefilled']
        labels = ['Filled in nothing'] + [f'Stopped after: {label}' for _, label in FIELDS] + ['Details were already filled in from last time']
        stopped = {}
        for items in filled.values():
            last = max((order.index(i) for i in items if i in order), default=-1)
            stopped[last] = stopped.get(last, 0) + 1
        stops = [(labels[i + 1], stopped[i]) for i in sorted(stopped)]

        added = {item: p for item, p, _ in top('add_to_cart', 300)}
        products = [(item, p, added.get(item, 0)) for item, p, _ in top('view_item', 15)]
        came = db.session.query(E.source, people).filter(E.at >= since, E.name == 'page_view').group_by(E.source).order_by(people.desc()).limit(8).all()
        bought = dict(db.session.query(E.source, people).filter(E.at >= since, E.name == 'purchase').group_by(E.source).all())
        sources = [(s, p, bought.get(s, 0)) for s, p in came]

        speeds = sorted(int(i) for i, in db.session.query(E.item).filter(E.at >= since, E.name == 'shown').order_by(E.id.desc()).limit(3000)
                        if i.isdigit() and 0 < int(i) < 60000)
        speed = dict(half=speeds[len(speeds) // 2] / 1000, most=speeds[int(len(speeds) * .75)] / 1000, pages=len(speeds)) if speeds else None

        orders = Order.query.filter(Order.created_at >= since, Order.status != 'cancelled').all()
        return render_template('admin/insights.html', days=days, funnel=funnel, stops=stops, products=products, sources=sources,
                               skipped=top('checkout_error', 8), missing=top('search_none'), searches=top('search'), speed=speed, errors=top('error', 8),
                               pages=top('page_view', 12), orders=len(orders), sales=sum(o.total for o in orders),
                               messenger=reached.get('contact', 0), any=bool(reached))

    return VisitEvent
