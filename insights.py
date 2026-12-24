"""Admin > Insights: what visitors do in the shop and where they stop.

base.html and store.js send one small message per page to /count. A visitor is a random code kept in
their own browser. The step 'left' carries the seconds and the percentage of the page seen. Names, phone numbers and addresses are never part of it.
"""
import json
import re
from datetime import datetime, timedelta

from flask import render_template, request, session

NAMES = {'page_view', 'view_item_list', 'view_item', 'add_to_cart', 'remove_from_cart', 'view_cart', 'begin_checkout',
         'checkout_step', 'checkout_prefilled', 'checkout_error', 'add_shipping_info', 'purchase', 'search', 'search_none',
         'contact', 'order_again', 'suggestion_added', 'language', 'install_tapped', 'app_installed', 'opened_as_app',
         'shown', 'error', 'visit', 'left', 'view_photo', 'choose_size', 'open_section'}
ROBOT = re.compile(r'bot|crawl|spider|headless|lighthouse|facebookexternalhit|preview', re.I)
KEEP_DAYS = 400
STEPS = [('page_view', 'Came to the website'), ('view_item', 'Opened a product'), ('add_to_cart', 'Added to cart'),
         ('begin_checkout', 'Opened the order form'), ('add_shipping_info', 'Chose a delivery area'), ('purchase', 'Ordered')]
HOURS = ['Midnight to 3 am', '3 to 6 am', '6 to 9 am', '9 am to noon', 'Noon to 3 pm', '3 to 6 pm', '6 to 9 pm', '9 pm to midnight']
FIELDS = [('name', 'Name'), ('phone', 'Mobile number'), ('zone', 'Delivery area'), ('city', 'District'), ('address', 'Address')]


def source_name(host):
    host = (host or '').lower()
    for part, name in (('facebook', 'Facebook'), ('fb', 'Facebook'), ('instagram', 'Instagram'), ('messenger', 'Messenger'),
                       ('google', 'Google'), ('tiktok', 'TikTok'), ('youtube', 'YouTube'), ('chatgpt', 'ChatGPT')):
        if part in host:
            return name
    return {'direct': 'Direct or unknown', 'ig': 'Instagram', '': 'Direct or unknown'}.get(host, host[:40])


# What a step in someone's visit is called. {} is the item sent with it.
SAID = {'visit': 'Came by: {}', 'view_item': 'Opened {}', 'choose_size': 'Chose the size {}', 'view_photo': 'Looked at another photo', 'open_section': 'Opened to read: {}',
        'add_to_cart': 'Added {} to the cart', 'remove_from_cart': 'Took {} out of the cart', 'view_cart': 'Looked at the cart',
        'begin_checkout': 'Opened the order form', 'checkout_prefilled': 'Details were filled in from last time', 'add_shipping_info': None,
        'purchase': 'ORDERED', 'search': 'Searched for {}', 'search_none': 'Searched for {}, found nothing', 'contact': 'Tapped Messenger',
        'order_again': 'Tapped Order again', 'suggestion_added': 'Took the suggestion {}', 'install_tapped': 'Tapped Keep on your phone',
        'app_installed': 'Installed the app', 'opened_as_app': 'Opened it as an app', 'error': 'An error happened: {}'}
PAGES = {'/': 'the home page', '/shop': 'the shop', '/sets': 'the sets', '/cart': 'the cart page', '/order-success': 'the thank you page',
         '/customers': 'customer reviews', '/blog': 'the blog', '/shipping': 'the delivery page', '/returns': 'the returns page', '/faq': 'the questions page',
         '/about': 'About us', '/privacy': 'the privacy page'}


def in_words(name, item):
    """One step of a visit in plain words, or None if another step already says it."""
    if name == 'page_view':
        path, _, part = item.removeprefix('/en').partition(' ')
        path = path or '/'
        if path.startswith(('/product/', '/bundle/', '/checkout')):
            return None
        if path.startswith('/blog/'):
            return 'Read the guide ' + path[6:].replace('-', ' ')
        return 'Opened ' + (part.replace('-', ' ') + ' in the shop' if part else PAGES.get(path, path))
    if name == 'left':
        seconds, _, seen = item.partition(' ')
        if not (seconds.isdigit() and seen.isdigit()):
            return None
        s = int(seconds)
        return f"Stayed {f'{s // 60} min {s % 60} s' if s >= 60 else f'{s} s'}, saw {seen}% of the page"
    if name == 'checkout_step':
        return 'Filled in: ' + dict(FIELDS).get(item, item)
    if name == 'checkout_error':
        return 'Tried to order, but this was empty or wrong: ' + dict(FIELDS).get(item, item)
    if name == 'language':
        return 'Changed the language'
    said = SAID.get(name)
    return said and ' '.join(said.format(item).split())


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

        # The latest visitors, step by step.
        who = request.args.get('who', '')
        has = lambda name: db.session.query(E.visitor).filter(E.at >= since, E.name == name)
        latest = db.session.query(E.visitor, db.func.max(E.id)).filter(E.at >= since)
        if who == 'ordered':
            latest = latest.filter(E.visitor.in_(has('purchase')))
        elif who == 'cart':
            latest = latest.filter(E.visitor.in_(has('add_to_cart')), E.visitor.notin_(has('purchase')))
        elif who == 'form':
            latest = latest.filter(E.visitor.in_(has('begin_checkout')), E.visitor.notin_(has('purchase')))
        latest = [v for v, _ in latest.group_by(E.visitor).order_by(db.func.max(E.id).desc()).limit(30)]
        found = {v: [] for v in latest}
        for e in E.query.filter(E.at >= since, E.visitor.in_(latest)).order_by(E.id) if latest else []:
            found[e.visitor].append(e)
        visitors = []
        for v in latest:
            events = found[v]
            names = {e.name for e in events}
            steps = [(e.at, said) for e in events if (said := in_words(e.name, e.item))]
            visitors.append(dict(
                at=events[-1].at, source=events[0].source, steps=steps[-150:], cut=max(0, len(steps) - 150),
                device=next((e.item.split(',')[0] for e in events if e.name == 'visit'), ''),
                reached='Ordered' if 'purchase' in names else 'Left the order form' if 'begin_checkout' in names else
                        'Left with a cart' if 'add_to_cart' in names else 'Looked at products' if 'view_item' in names else 'Looked around'))

        left = {}
        for visitor, item in db.session.query(E.visitor, E.item).filter(E.at >= since, E.name == 'add_to_cart', E.item != '').distinct():
            if visitor not in ordered:
                left[item] = left.get(item, 0) + 1
        left = sorted(left.items(), key=lambda x: -x[1])[:10]
        kinds = {}
        for item, p, _ in top('visit', 8):
            for part in item.split(', '):
                kinds[part] = kinds.get(part, 0) + p
        hours = [0] * 8
        hour = db.extract('hour', E.at)
        for h, p in db.session.query(hour, people).filter(E.at >= since, E.name == 'page_view').group_by(hour):
            hours[(int(h) + 6) % 24 // 3] += p
        hours = [(label, p, round(100 * p / max(hours))) for label, p in zip(HOURS, hours)] if any(hours) else []
        read = sorted(int(i.split()[0]) for i, in db.session.query(E.item).filter(E.at >= since, E.name == 'left').order_by(E.id.desc()).limit(3000) if i.split()[0].isdigit())

        speeds = sorted(int(i) for i, in db.session.query(E.item).filter(E.at >= since, E.name == 'shown').order_by(E.id.desc()).limit(3000)
                        if i.isdigit() and 0 < int(i) < 60000)
        speed = dict(half=speeds[len(speeds) // 2] / 1000, most=speeds[int(len(speeds) * .75)] / 1000, pages=len(speeds)) if speeds else None

        orders = Order.query.filter(Order.created_at >= since, Order.status != 'cancelled').all()
        return render_template('admin/insights.html', days=days, funnel=funnel, stops=stops, products=products, sources=sources,
                               skipped=[(dict(FIELDS).get(item, item), p, t) for item, p, t in top('checkout_error', 8)], missing=top('search_none'), searches=top('search'), speed=speed, visitors=visitors, who=who, left=left, kinds=sorted(kinds.items(), key=lambda x: -x[1]), hours=hours,
                               stay=read[len(read) // 2] if read else None, sections=top('open_section'), errors=top('error', 8),
                               pages=top('page_view', 12), orders=len(orders), sales=sum(o.total for o in orders),
                               messenger=reached.get('contact', 0), any=bool(reached))

    return VisitEvent
