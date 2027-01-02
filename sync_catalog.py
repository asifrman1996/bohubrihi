"""Bring the shop's products in line with the price list in storefront.py.

    python sync_catalog.py            show what would change, change nothing
    python sync_catalog.py --apply    save a backup file, then make the changes
    ... --reviews FILE.json           also add customer quotes for the home page: [{"name", "text"}]

Works on the database in DATABASE_URL. Orders, customers and reviews are never
touched, and nothing is deleted except product sizes and default FAQs that are
being replaced: products that are not on the price list are hidden (out of stock).
"""
import json
import os
import re
import sys
from datetime import datetime

import posts
import product_text as pt
import storefront as sf
from product_text import fingerprint
from site_text import ANNOUNCEMENT, OLD_PAGES, PAGES
from app import (app, db, BlogPost, Bundle, BundleItem, CatalogBackup, Category, Page, Product, ProductFAQ, ProductImage,
                 ProductVariant, SiteSetting, Testimonial, _seed_product_faqs)

# The three answers the old site added to every product. They promise 7-day returns.
OLD_FAQS = {'Is this product safe for sensitive skin?', 'How long will delivery take?', 'What is your return policy?'}

# Old home banners and announcement advertise prices that are no longer right.
CLEAR_SETTINGS = [f'hero_{f}{s}' for s in ('', '_2', '_3')
                  for f in ('headline', 'subheadline', 'button_text', 'button_link', 'image_url')] + ['logo_url']

log = []


def change(obj, label, **values):
    for field, new in values.items():
        old = getattr(obj, field)
        if old != new:
            log.append(f'{label}: {field} {old!r} -> {new!r}')
            setattr(obj, field, new)


def backup_data():
    def rows(model):
        return [{c.name: getattr(r, r.__mapper__.get_property_by_column(c).key) for c in model.__table__.columns} for r in model.query.all()]
    return {m.__tablename__: rows(m) for m in (Product, ProductVariant, ProductImage, ProductFAQ,
                                               Bundle, BundleItem, Page, SiteSetting)}


def backup():
    data = backup_data()
    path = f'catalog_backup_{datetime.utcnow():%Y%m%d_%H%M%S}.json'
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1, default=str)
    return path


def sync():
    cats = {c.slug: c for c in Category.query.all()}
    missing = {c['category'] for c in sf.CATALOG} - set(cats)
    if missing:
        raise SystemExit(f'Missing categories: {missing}')

    by_id = {p.id: p for p in Product.query.all()}
    by_name = {sf.key(p.name): p for p in by_id.values()}
    kept = {}
    for c in sf.CATALOG:
        p = by_name.get(sf.key(c['name'])) or by_id.get(c['old_id'])
        price = dict(c['sizes'])[c['regular']]
        if not p:
            p = Product(name=c['name'], price=price, category_id=cats[c['category']].id, description='')
            db.session.add(p)
            db.session.flush()
            log.append(f"NEW product {c['name']}")
        kept[c['name']] = p
        many = len(c['sizes']) > 1
        change(p, c['name'], name=c['name'], price=float(price), original_price=None,
               category_id=cats[c['category']].id, in_stock=True, featured=c['name'] in sf.HOME_PICKS,
               weight='' if many else c['regular'],
               image=f"products/{c['image']}.webp" if c['image'] else '')
        want = [(label, float(pr)) for label, pr in c['sizes']] if many else []
        have = [(v.label, v.price) for v in p.variants]
        if want != have:
            log.append(f"{c['name']}: sizes {have} -> {want}")
            p.variants = [ProductVariant(label=l, price=pr, sort_order=i) for i, (l, pr) in enumerate(want)]
        # The old long texts (and lines like "SPF 50") are replaced. Anything written since then is kept.
        thin = len(re.sub(r'<[^>]+>|&nbsp;|\s', '', p.description or '')) < 20
        if thin or pt.fingerprint(p.description) in pt.OLD_TEXTS:
            change(p, c['name'], description=pt.description(c['name']), ingredients=pt.ingredients(c['name']), short_description='')
        elif p.description != pt.description(c['name']):
            log.append(f"KEPT the text written in the admin for {c['name']}")
        for img in list(p.images):
            log.append(f"{c['name']}: old gallery picture unlinked")
            db.session.delete(img)

    ids = {p.id for p in kept.values()}
    for p in by_id.values():
        if p.id not in ids:
            change(p, f'NOT ON PRICE LIST {p.name}', in_stock=False, featured=False)

    set_keys = {sf.key(s['name']) for s in sf.SETS}
    for b in Bundle.query.all():
        if sf.key(b.name) not in set_keys:
            change(b, f'OLD BUNDLE {b.name}', in_stock=False, featured=False)
    for s in sf.SETS:
        items = [kept[n] for n in s['items']]
        total = float(sum(p.price for p in items))
        b = next((b for b in Bundle.query.all() if sf.key(b.name) == sf.key(s['name'])), None)
        if not b:
            b = Bundle(name=s['name'], price=sf.set_price(total), original_price=total)
            db.session.add(b)
            log.append(f"NEW set {s['name']} {sf.set_price(total):.0f}")
        change(b, s['name'], price=sf.set_price(total), original_price=total, in_stock=True, featured=True, is_deal=False)
        if [i.product_id for i in b.items] != [p.id for p in items]:
            b.items = [BundleItem(product_id=p.id, quantity=1) for p in items]

    for f in ProductFAQ.query.filter(ProductFAQ.question.in_(OLD_FAQS)).all():
        db.session.delete(f)
        log.append(f'FAQ removed from product {f.product_id}: {f.question}')
    for slug, body in PAGES.items():
        page = db.session.get(Page, slug)
        if page and not (page.body or '').strip():
            change(page, f'Page {slug}', body=body)
    for k in CLEAR_SETTINGS:
        s = db.session.get(SiteSetting, k)
        if s and s.value:
            change(s, f'Setting {k}', value='')
    s = db.session.get(SiteSetting, 'announcement_text')
    if s:
        change(s, 'Setting announcement_text', value=ANNOUNCEMENT)


def add_reviews(path):
    """No star rating is stored: these customers wrote words, not stars."""
    with open(path, encoding='utf-8') as f:
        quotes = json.load(f)
    have = {t.review_text for t in Testimonial.query.all()}
    for q in quotes:
        if q['text'] not in have:
            db.session.add(Testimonial(customer_name=q['name'], review_text=q['text'], star_rating=0))
            log.append(f"NEW home page review from {q['name']}")


def update_once(name):
    """Run by the web server when it starts. The backup and all changes are saved together or not at all,
    and the backup's name makes sure that it happens only once."""
    with app.app_context():
        try:
            if db.session.get(CatalogBackup, name):
                return
            saved = CatalogBackup(name=name, data=json.dumps(backup_data(), ensure_ascii=False, default=str))
            db.session.add(saved)
            db.session.flush()  # a second server process stops here
            with db.session.no_autoflush:
                sync()
                add_reviews(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'home_reviews.json'))
            saved.changes = '\n'.join(log)
            db.session.commit()
            print(f'Catalog update {name}: {len(log)} changes', flush=True)
        except (Exception, SystemExit):
            db.session.rollback()
            app.logger.exception('Catalog update %s failed; nothing was changed', name)
            return
        _seed_product_faqs()


# Each new price list: a name, and the products it changes with the size and price they had before.
# None: a new product, or one that is no longer in storefront.py and is taken off the shop.
PRICE_CHANGES = {'prices-2026-12-26': {
    'Silk Hair Serum': ('30ml', 490), 'Cheek Serum': ('30ml', 490), 'Brightening Serum': None},
    'prices-2026-12-26-b': {'Thick Root Serum': None},
    'prices-2027-01-02': {'Sunshine BB Cream': ('75ml', 250)}}


def update_prices():
    """Bring single-size products to a new price list, once. One that was changed in the admin since is left as it is."""
    with app.app_context():
        for name, before in PRICE_CHANGES.items():
            if db.session.get(SiteSetting, name):
                continue
            try:
                done = []
                db.session.add(SiteSetting(key=name, value=''))
                db.session.flush()  # a second server process stops here
                for c in (c for c in sf.CATALOG if c['name'] in before):
                    p = next((p for p in Product.query if sf.key(p.name) == sf.key(c['name'])), None)
                    (size, price), old = c['sizes'][0], before[c['name']]
                    if not p and not old:
                        db.session.add(Product(name=c['name'], price=float(price), weight=size, image='', in_stock=True,
                                               category_id=Category.query.filter_by(slug=c['category']).one().id,
                                               description=pt.description(c['name']), ingredients=pt.ingredients(c['name'])))
                    elif p and old and not p.variants and ((p.weight or '').strip(), p.full_price) == old:
                        p.price, p.weight = float(price), size
                    else:
                        done.append(f"KEPT {c['name']}")
                        continue
                    done.append(f"{c['name']}: {old} -> {(size, price)}")
                for p in Product.query.filter(Product.name.in_(set(before) - {c['name'] for c in sf.CATALOG})):
                    p.in_stock = p.featured = False
                    done.append(f'{p.name}: taken off')
                db.session.get(SiteSetting, name).value = '\n'.join(done)
                db.session.commit()
                print(f'Price update {name}:', '; '.join(done), flush=True)
            except Exception:
                db.session.rollback()
                app.logger.exception('Price update %s failed; nothing was changed', name)
                continue
            _seed_product_faqs()


def update_texts():
    """Bring product texts that are still an older one of ours to the newest. A text written in the admin is kept."""
    with app.app_context():
        for p in Product.query.filter(Product.name.in_(pt.TEXTS)):
            if pt.fingerprint(p.description) in pt.OLD_TEXTS:
                p.description, p.ingredients = pt.description(p.name), pt.ingredients(p.name)
        db.session.commit()


# New pictures for products that are already on sale, with the picture each had before. One chosen in the admin is kept.
OLD_PICTURES = {'Silk Hair Serum': 'products/silk-hair-serum.webp', 'Cheek Serum': 'products/cheek-serum.webp', 'Brightening Serum': ''}


def update_pictures():
    with app.app_context():
        for c in sf.CATALOG:
            if c['name'] not in OLD_PICTURES:
                continue
            old, new = OLD_PICTURES[c['name']], f"products/{c['image']}.webp"
            Product.query.filter(Product.name == c['name'], db.func.coalesce(Product.image, '') == old).update({'image': new}, synchronize_session=False)
            if old:
                BlogPost.query.filter_by(cover_image=old).update({'cover_image': new}, synchronize_session=False)
        db.session.commit()


def update_pages():
    with app.app_context():
        for slug, body in PAGES.items():
            page = db.session.get(Page, slug)
            if page and fingerprint(page.body) in OLD_PAGES:
                page.body = body
        db.session.commit()


def start_sold_out():
    """What was out of stock when the switch was made (28 December 2026). Runs once; after that only the admin changes it."""
    with app.app_context():
        if not db.session.get(SiteSetting, 'sold_out'):
            ids = [i for i, in db.session.query(Product.id).filter(Product.name == 'Double Cleansing Bar')]
            db.session.add(SiteSetting(key='sold_out', value=json.dumps(ids)))
            db.session.commit()


def add_guides():
    """Put each guide of posts.py on the blog once. Editing or deleting it in the admin is final."""
    with app.app_context():
        saved = db.session.get(SiteSetting, 'guides_added')
        done = json.loads(saved.value or '[]') if saved else []
        now = datetime.utcnow()  # one time for all, so the blog keeps this order
        for guide in posts.POSTS:
            post = BlogPost.query.filter_by(slug=guide['slug']).first()
            if post and posts.fingerprint(post.title + post.body) in guide['old']:
                post.title, post.body = guide['title'][0], guide['body'][0]
            if guide['slug'] in done:
                continue
            if not post:
                db.session.add(BlogPost(slug=guide['slug'], title=guide['title'][0], body=guide['body'][0], published=True, created_at=now,
                                        cover_image=f"products/{guide['picture']}.webp"))
            done.append(guide['slug'])
        if not saved:
            saved = SiteSetting(key='guides_added')
            db.session.add(saved)
        saved.value = json.dumps(done)
        db.session.commit()


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    with app.app_context():
        apply = '--apply' in sys.argv
        if apply:
            print('Backup saved:', backup())
        with db.session.no_autoflush:
            sync()
            if '--reviews' in sys.argv:
                add_reviews(sys.argv[sys.argv.index('--reviews') + 1])
        print('\n'.join(log))
        print(f'{len(log)} changes', 'applied.' if apply else 'found. Nothing was changed; add --apply to make them.')
        if apply:
            db.session.commit()
            _seed_product_faqs()
        else:
            db.session.rollback()
