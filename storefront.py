"""Price list, Bangla names and concern guide used by the storefront.

Source: Bohubrihi price list of December 2026 (66 products, less Healing Oil, Hair Vanish Cream and Thick Root Serum, which are no longer sold) and the moderators' Suggestion Guide.
Neem Toner and Pore Minimizing Toner stay at 450, whatever the list says (the owner's decision).
The small trial sizes on the price list are left out, except for soaps, which keep the 20g bar.
sync_catalog.py copies prices and sizes from here into the database (PRICE_CHANGES there names the products of each new price list).
"""
import json
import os
import re

from product_text import TEXTS

HAIR, FACE, BODY, SOAP = 'hair-care', 'face-care', 'body-care', 'soaps'

BEST_LIQUID = [('120ml', 290), ('400ml', 850)]
BEST_JAR = [('75ml', 290), ('200ml', 690)]
BEST_POWDER = [('75g', 290), ('200g', 690)]
LIQUID = [('120ml', 250)]
JAR = [('75ml', 250)]
BAR = [('20g', 99), ('60g', 250)]
BEST_BAR = [('20g', 99), ('60g', 300)]


def _p(name, bn, category, sizes, regular=None, old_id=None, image=None, best=False, premium=False):
    """regular = label of the size sold by default; old_id = the product's id on the live site."""
    if regular is None:
        regular = sizes[-1 if category == SOAP else 0][0]  # soaps list the small bar first
    return dict(name=name, bn=bn, category=category, sizes=sizes, regular=regular,
                old_id=old_id, image=image, best=best, premium=premium)


CATALOG = [
    _p('Bohubrihi Conditioner', 'বহুব্রীহি কন্ডিশনার', HAIR, BEST_LIQUID, best=True),
    _p('Bohubrihi Hair Oil', 'বহুব্রীহি হেয়ার অয়েল', HAIR, BEST_LIQUID, old_id=3, image='hair-oil', best=True),
    _p('Bohubrihi Shampoo', 'বহুব্রীহি শ্যাম্পু', HAIR, BEST_LIQUID, best=True),
    _p('Hair Talc Pack', 'হেয়ার ট্যালক প্যাক', HAIR, BEST_POWDER, old_id=55, image='hair-talc-pack', best=True),
    _p('Silk Hair Serum', 'সিল্ক হেয়ার সিরাম', HAIR, [('50ml', 800)], old_id=17, image='silk-hair-serum-50ml', best=True),
    _p('Bliss Gel', 'ব্লিস জেল', FACE, BEST_JAR, old_id=35, image='bliss-gel', best=True),
    _p('Brightening Serum', 'ব্রাইটেনিং সিরাম', FACE, [('50ml', 950)], image='brightening-serum-50ml', best=True),
    _p('Butter Glow Face Wash', 'বাটার গ্লো ফেসওয়াশ', FACE, BEST_LIQUID, old_id=1, image='butter-glow-face-wash', best=True),
    _p('Cheek Serum', 'চিক সিরাম', FACE, [('50ml', 850)], old_id=37, image='cheek-serum-50ml', best=True),
    _p('Cream Face Pack', 'ক্রিম ফেস-প্যাক', FACE, BEST_JAR, old_id=23, image='cream-face-pack', best=True),
    _p('Lip Scrub', 'লিপ স্ক্রাব', FACE, [('15ml', 150)], old_id=51, image='lip-scrub', best=True),
    _p('Lip Soother', 'লিপ সুদার', FACE, [('15ml', 150)], old_id=50, image='lip-soother', best=True),
    _p('Mite Cream', 'মাইট ক্রিম', FACE, JAR, old_id=8, image='mite-cream', best=True),
    _p('Oil Control Face Wash', 'অয়েল কন্ট্রোল ফেসওয়াশ', FACE, BEST_LIQUID, old_id=58, image='oil-control-face-wash', best=True),
    _p('Pore Minimizing Toner', 'পোর মিনিমাইজিং টোনার', FACE, [('120ml', 450)], best=True),
    _p('Radiance Nectar', 'রেডিয়েন্স নেক্টার (অ্যান্টি-রিংকেল ক্রিম)', FACE, [('75ml', 650)], image='radiance-nectar', best=True, premium=True),
    _p('Shimmering Cream', 'শিমারিং ক্রিম', FACE, BEST_JAR, old_id=32, image='shimmering-cream', best=True),
    _p('Sunscreen', 'সানস্ক্রিন', FACE, BEST_JAR, old_id=7, image='sunscreen', best=True),
    _p('Brightening Boost', 'ব্রাইটেনিং বুস্ট', FACE, BEST_POWDER, old_id=36, image='brightening-boost', best=True),
    _p('Luminous Scrub', 'লুমিনাস স্ক্রাব (বডি স্ক্রাব)', BODY, BEST_LIQUID, old_id=6, image='luminous-scrub', best=True),
    _p('Collagen Bar', 'কোলাজেন বার', SOAP, [('60g', 450)], image='collagen-bar', best=True, premium=True),
    _p('Double Cleansing Bar', 'ডাবল ক্লেনজিং বার', SOAP, BEST_BAR, old_id=28, image='double-cleansing-bar', best=True),
    _p('Hydrava Soap', 'হাইড্রাভা সাবান', SOAP, [('60g', 450)], image='hydrava-soap', best=True, premium=True),
    _p('Kojic Special Bar', 'কোজিক স্পেশাল বার', SOAP, [('60g', 450)], old_id=27, image='kojic-special-bar', best=True, premium=True),
    _p('Papaya Soap', 'পেঁপে সাবান', SOAP, BEST_BAR, old_id=31, image='papaya-soap', best=True),
    _p('Pimple Care Bar', 'পিম্পল কেয়ার বার', SOAP, BEST_BAR, best=True),
    _p('Saffron Goat Milk Soap', 'জাফরান গোট মিল্ক সাবান', SOAP, [('20g', 150), ('60g', 450)], old_id=29, image='saffron-goat-milk-soap', best=True, premium=True),

    _p('Anti-Dandruff Oil', 'এন্টি-ড্যানড্রাফ অয়েল', HAIR, LIQUID, old_id=70, image='anti-dandruff-oil'),
    _p('Anti-Dandruff Shampoo', 'এন্টি-ড্যানড্রাফ শ্যাম্পু', HAIR, LIQUID, old_id=56, image='anti-dandruff-shampoo'),
    _p('Frizz Fighter', 'ফ্রিজ ফাইটার', HAIR, LIQUID, old_id=44, image='frizz-fighter'),
    _p('Hair Emergency Gel', 'হেয়ার ইমার্জেন্সি জেল', HAIR, LIQUID, old_id=18, image='hair-emergency-gel'),
    _p('Hair Mist', 'হেয়ার মিস্ট', HAIR, [('120ml', 250)], old_id=43, image='hair-mist'),
    _p('Hair Spa Mask', 'হেয়ার স্পা মাস্ক', HAIR, JAR, old_id=42, image='hair-spa-mask'),
    _p('Saffron Hair Oil', 'জাফরান হেয়ার অয়েল', HAIR, [('120ml', 450)], old_id=40, image='saffron-hair-oil', premium=True),
    _p('Saffron Shampoo', 'জাফরান শ্যাম্পু', HAIR, [('120ml', 450)], old_id=41, image='saffron-shampoo', premium=True),
    _p('Bliss Cream', 'ব্লিস ক্রিম', FACE, JAR),
    _p('Charcoal Mask', 'চারকোল মাস্ক', FACE, JAR),
    _p('Charcoal Scrub', 'চারকোল স্ক্রাব', FACE, LIQUID, old_id=16, image='charcoal-scrub'),
    _p('Coffee Scrub', 'কফি স্ক্রাব', FACE, LIQUID, old_id=12, image='coffee-scrub'),
    _p('Collagen Gel', 'কোলাজেন জেল', FACE, JAR),
    _p('Eye Gel', 'আই জেল', FACE, JAR, old_id=33),
    _p('Glow Silk Cream', 'গ্লো সিল্ক ক্রিম', FACE, JAR, old_id=5, image='glow-silk-cream'),
    _p('Mango Face Wash', 'ম্যাংগো ফেসওয়াশ', FACE, JAR, image='mango-face-wash'),
    _p('Mesta Out Cream', 'মেস্তা আউট ক্রিম', FACE, JAR, old_id=38, image='mesta-out-cream'),
    _p('Neem Toner', 'নিম টোনার', FACE, [('120ml', 450)], old_id=21, image='neem-toner'),
    _p('Saffron Cream', 'জাফরান ক্রিম', FACE, [('75ml', 450)], old_id=4, image='saffron-cream', premium=True),
    _p('Saffron Face Wash', 'জাফরান ফেসওয়াশ', FACE, [('120ml', 450)], premium=True),
    _p('Saffron Gel', 'জাফরান জেল', FACE, [('75ml', 450)], old_id=39, image='saffron-gel', premium=True),
    _p('Sunshine BB Cream', 'সানশাইন বিবি ক্রিম', FACE, [('75ml', 390)], old_id=68, image='sunshine-bb-cream'),
    _p('Ultra Hydrating Day Cream', 'আল্ট্রা হাইড্রেটিং ডে ক্রিম', FACE, JAR, old_id=25, image='ultra-hydrating-day-cream'),
    _p('Ultra Hydrating Night Cream', 'আল্ট্রা হাইড্রেটিং নাইট ক্রিম', FACE, JAR, old_id=67, image='ultra-hydrating-night-cream'),
    _p('Vitamin Glow Shot', 'ভিটামিন গ্লো শট', FACE, JAR),
    _p('De-Tan Pack', 'ডি-ট্যান প্যাক', FACE, [('75g', 250)], old_id=63, image='de-tan-pack'),
    _p('Silk Lotion', 'সিল্ক লোশন', BODY, [('120ml', 250)], old_id=45, image='silk-lotion'),
    _p('Foot Cream', 'ফুট ক্রিম', BODY, JAR, old_id=53, image='foot-cream'),
    _p('Foot Revive', 'ফুট রিভাইভ', BODY, [('120ml', 250)], old_id=59, image='foot-revive'),
    _p('Hand Cream', 'হ্যান্ড ক্রিম', BODY, JAR, old_id=54, image='hand-cream'),
    _p('Saffron Body Wash', 'জাফরান বডি ওয়াশ', BODY, [('120ml', 450)], old_id=24, image='saffron-body-wash', premium=True),
    _p('Aloevera Bar', 'অ্যালোভেরা বার', SOAP, BAR, old_id=34, image='aloevera-bar'),
    _p('Charcoal Bar', 'চারকোল বার', SOAP, BAR, old_id=49, image='charcoal-bar'),
    _p('Neem Bar', 'নিম বার', SOAP, BAR, old_id=20, image='neem-bar'),
    _p('Smoothing Bar', 'স্মুথিং বার', SOAP, BAR, old_id=48, image='smoothing-bar'),
    _p('Ubtan Bar', 'উবটান বার', SOAP, BAR, old_id=46, image='ubtan-bar'),
]

# Best sellers shown first on the home page.
HOME_PICKS = ['Sunscreen', 'Bohubrihi Hair Oil', 'Cream Face Pack', 'Kojic Special Bar',
              'Oil Control Face Wash', 'Shimmering Cream', 'Luminous Scrub', 'Saffron Goat Milk Soap']

# Three products beside the question at the top of the home page, for each tab (computer screens).
HERO_PICKS = {
    'hair': ['Bohubrihi Hair Oil', 'Hair Talc Pack', 'Silk Hair Serum', 'Anti-Dandruff Shampoo'],
    'face': ['Oil Control Face Wash', 'Sunscreen', 'Cream Face Pack', 'Bliss Gel'],
    'body': ['Luminous Scrub', 'Lip Scrub', 'Foot Cream', 'Silk Lotion'],
}

# Full-size sets at price-list prices (no discount is implied).
SETS = [
    dict(name='Glow Care Set', bn='গ্লো কেয়ার সেট', concern='brightening',
         items=['Saffron Goat Milk Soap', 'Shimmering Cream', 'Sunscreen']),
    dict(name='Acne Care Set', bn='ব্রণের যত্ন সেট', concern='acne',
         items=['Oil Control Face Wash', 'Pimple Care Bar', 'Sunscreen']),
    dict(name='Hair Care Set', bn='চুলের যত্ন সেট', concern='hair-fall',
         items=['Bohubrihi Shampoo', 'Bohubrihi Hair Oil', 'Bohubrihi Conditioner']),
]

SET_DISCOUNT = 5  # percent below the products bought one by one


def set_price(total):
    """Rounded to the nearest 5 taka."""
    return float(round(total * (100 - SET_DISCOUNT) / 500) * 5)


CONCERN_GROUPS = [('hair', 'চুল', 'Hair'), ('face', 'মুখ', 'Face'), ('body', 'ঠোঁট ও শরীর', 'Lips & body')]
# Each part of the shop keeps one colour everywhere (style.css, .t-hair-care and so on).
GROUP_TINT = {'hair': HAIR, 'face': FACE, 'body': BODY}
CATEGORY_PICTURE = {HAIR: 'hair-oil', FACE: 'cream-face-pack', BODY: 'luminous-scrub', SOAP: 'saffron-goat-milk-soap'}


def _c(slug, group, bn, en, *products):
    return dict(slug=slug, group=group, bn=bn, en=en, products=list(products))


CONCERNS = [
    _c('hair-fall', 'hair', 'চুল পড়া', 'Hair fall', 'Bohubrihi Hair Oil', 'Bohubrihi Shampoo', 'Hair Talc Pack', 'Hair Emergency Gel', 'Saffron Hair Oil', 'Saffron Shampoo'),
    _c('rough-hair', 'hair', 'রুক্ষ চুল', 'Rough hair', 'Bohubrihi Conditioner', 'Bohubrihi Hair Oil', 'Bohubrihi Shampoo', 'Hair Talc Pack', 'Silk Hair Serum'),
    _c('dandruff', 'hair', 'খুশকি', 'Dandruff', 'Anti-Dandruff Oil', 'Anti-Dandruff Shampoo'),
    _c('frizzy-hair', 'hair', 'ফ্রিজি চুল', 'Frizzy hair', 'Frizz Fighter', 'Silk Hair Serum'),
    _c('split-ends', 'hair', 'আগা ফাটা', 'Split ends', 'Bohubrihi Conditioner', 'Bohubrihi Hair Oil', 'Bohubrihi Shampoo', 'Hair Talc Pack', 'Hair Spa Mask'),
    _c('thin-hair', 'hair', 'পাতলা চুল', 'Thin hair', 'Bohubrihi Conditioner', 'Bohubrihi Hair Oil', 'Bohubrihi Shampoo', 'Hair Talc Pack', 'Silk Hair Serum'),
    _c('oily-scalp', 'hair', 'তৈলাক্ত স্ক্যাল্প', 'Oily scalp', 'Frizz Fighter'),
    _c('dull-hair', 'hair', 'নিষ্প্রাণ চুল', 'Dull hair', 'Silk Hair Serum', 'Hair Mist', 'Saffron Hair Oil', 'Saffron Shampoo'),

    _c('acne', 'face', 'ব্রণ', 'Acne-prone skin', 'Oil Control Face Wash', 'Neem Toner', 'Pimple Care Bar', 'Cream Face Pack'),
    _c('acne-marks', 'face', 'ব্রণের দাগ', 'Acne marks', 'Cream Face Pack', 'Neem Toner', 'Mite Cream', 'Brightening Boost', 'Oil Control Face Wash', 'Mango Face Wash'),
    _c('brightening', 'face', 'উজ্জ্বলতা', 'Brightening', 'Brightening Boost', 'Brightening Serum', 'Shimmering Cream', 'Butter Glow Face Wash', 'Luminous Scrub', 'Pore Minimizing Toner', 'Cheek Serum', 'Papaya Soap', 'Saffron Face Wash', 'Saffron Gel', 'Saffron Cream'),
    _c('melasma', 'face', 'মেছতা', 'Melasma', 'Mesta Out Cream', 'Kojic Special Bar', 'Oil Control Face Wash'),
    _c('oily-skin', 'face', 'তৈলাক্ত ত্বক', 'Oily skin', 'Oil Control Face Wash', 'Charcoal Mask', 'Charcoal Bar', 'Coffee Scrub'),
    _c('dry-skin', 'face', 'শুষ্ক ত্বক', 'Dry skin', 'Ultra Hydrating Day Cream', 'Ultra Hydrating Night Cream', 'Bliss Cream', 'Butter Glow Face Wash', 'Luminous Scrub', 'Mango Face Wash', 'Aloevera Bar', 'Hydrava Soap'),
    _c('sensitive-skin', 'face', 'সংবেদনশীল ত্বক', 'Sensitive skin', 'Bliss Gel', 'Pore Minimizing Toner', 'Butter Glow Face Wash', 'Luminous Scrub', 'Aloevera Bar'),
    _c('open-pores', 'face', 'বড় লোমকূপ', 'Open pores', 'Pore Minimizing Toner', 'Charcoal Scrub', 'Double Cleansing Bar', 'Luminous Scrub', 'Smoothing Bar'),
    _c('sun-tan', 'face', 'রোদে পোড়া', 'Sun tan', 'De-Tan Pack', 'Ubtan Bar', 'Brightening Boost'),
    _c('dark-circles', 'face', 'চোখের নিচে কালি', 'Dark circles', 'Eye Gel'),
    _c('fine-lines', 'face', 'বয়সের ছাপ', 'Fine lines', 'Radiance Nectar', 'Collagen Gel', 'Collagen Bar', 'Cheek Serum'),

    _c('lips', 'body', 'ঠোঁট ফাটা', 'Chapped lips', 'Lip Scrub', 'Lip Soother'),
    _c('cracked-heels', 'body', 'পা ফাটা', 'Cracked heels', 'Foot Cream', 'Foot Revive'),
    _c('rough-hands', 'body', 'রুক্ষ হাত', 'Rough hands', 'Hand Cream', 'Silk Lotion'),
    _c('body-skin', 'body', 'রুক্ষ শরীর', 'Rough body skin', 'Luminous Scrub', 'Silk Lotion', 'Saffron Body Wash', 'Hydrava Soap', 'Smoothing Bar'),
    _c('body-acne', 'body', 'পিঠে ব্রণ', 'Body acne', 'Pimple Care Bar', 'Neem Bar', 'Collagen Bar'),
]

# Cautions from the guide's product notes, shown on the product page.
NOTES = {
    'Glow Silk Cream': ('সর্বোচ্চ ৪ ঘণ্টা রাখুন, তারপর ধুয়ে ফেলুন।', 'Leave on for 4 hours at most, then wash off.'),
}

# Must not be used during pregnancy (the COO, 28 December 2026). Said wherever the product or a set with it is shown.
NOT_IN_PREGNANCY = ('Radiance Nectar',)


def caution(*names):
    """(Bangla, English) for the products or sets that need it, else None."""
    found = [n for n in NOT_IN_PREGNANCY if key(n) in {key(x) for x in names}]
    return found and (f"গর্ভাবস্থায় {' আর '.join(map(bn_name, found))} ব্যবহার করবেন না।", f"Do not use {' or '.join(found)} during pregnancy.") or None


CATEGORY_BN = {HAIR: 'চুলের যত্ন', FACE: 'মুখের যত্ন', BODY: 'শরীরের যত্ন', SOAP: 'সাবান', 'accessories': 'অ্যাকসেসরিজ'}


# app.py fills these with what the admin changed.
own = lambda: {}      # {key: {'bn': Bangla name, 'concerns': [slugs]}}
renamed = lambda: {}  # {key of the new name: key of the name in the list above}


def key(name):
    k = re.sub(r'[^a-z0-9]+', '', (name or '').lower())
    return renamed().get(k, k)


BY_KEY = {key(c['name']): c for c in CATALOG}
SETS_BY_KEY = {key(s['name']): s for s in SETS}
CONCERNS_BY_PRODUCT = {}
for _concern in CONCERNS:
    for _name in _concern['products']:
        assert key(_name) in BY_KEY, _name
        CONCERNS_BY_PRODUCT.setdefault(key(_name), []).append(_concern)


def bn_name(name):
    k = key(name)
    entry = BY_KEY.get(k) or SETS_BY_KEY.get(k)
    return own().get(k, {}).get('bn') or (entry['bn'] if entry else '')


def show_name(name, lang):
    """'Bliss Gel – 75ml' -> 'ব্লিস জেল – 75ml' for a Bangla reader."""
    base, dash, size = (name or '').partition(' – ')
    return (lang == 'bn' and bn_name(base) or base) + dash + size


def is_premium(name):
    return BY_KEY.get(key(name), {}).get('premium', False)


def concerns_for(name):
    chosen = own().get(key(name), {}).get('concerns')
    if chosen is not None:
        return [c for c in CONCERNS if c['slug'] in chosen]
    return CONCERNS_BY_PRODUCT.get(key(name), [])


# What a product does in a routine. The cart never suggests a second one of the same kind.
STEPS = [('wash', ('Face Wash', 'Body Wash', 'Soap', 'Bar')), ('shampoo', ('Shampoo',)), ('conditioner', ('Conditioner', 'Hair Spa')),
         ('oil', ('Hair Oil', 'Dandruff Oil')), ('sun', ('Sunscreen',)), ('toner', ('Toner',)), ('scrub', ('Scrub',)),
         ('pack', ('Pack', 'Mask')), ('serum', ('Serum', 'Frizz')), ('cream', ('Cream', 'Gel', 'Lotion', 'Boost', 'Nectar'))]
# Used when the concerns above have nothing left to offer.
ALWAYS_USEFUL = {HAIR: ['Bohubrihi Hair Oil', 'Bohubrihi Shampoo'], FACE: ['Sunscreen', 'Oil Control Face Wash'],
                 SOAP: ['Luminous Scrub', 'Sunscreen'], BODY: ['Luminous Scrub', 'Saffron Goat Milk Soap']}


def step(name):
    return next((s for s, words in STEPS if any(w in name for w in words)), name)


def goes_with(name):
    """Keys of products to use together with this one, best first: its set, then its concerns."""
    entry = BY_KEY.get(key(name))
    if not entry:
        return []
    names = [i for s in SETS if entry['name'] in s['items'] for i in s['items']]
    names += [i for c in concerns_for(name) for i in c['products']]
    # A shared concern can still be another part of the body ("dry skin" soap and face cream), so stay close.
    near = {entry['category'], SOAP} if entry['category'] != HAIR else {HAIR}
    names = [n for n in names if BY_KEY[key(n)]['category'] in near or n == 'Sunscreen']
    names += ALWAYS_USEFUL.get(entry['category'], [])
    return list(dict.fromkeys(key(n) for n in names if step(n) != step(name)))


# How customers type things: Bangla, and Bangla in English letters.
CONCERN_WORDS = {
    'hair-fall': 'chul pora pore jacche hairfall chul porche', 'rough-hair': 'rukkho rukho chul',
    'dandruff': 'khushki khuski kushki', 'frizzy-hair': 'frizz frizi chul', 'split-ends': 'aga fata chul',
    'thin-hair': 'patla chul', 'oily-scalp': 'teltele matha scalp', 'dull-hair': 'chul shine',
    'acne': 'bron brono pimple brun ব্রন', 'acne-marks': 'bron broner dag kalo dag dark spots ব্রন কালো দাগ',
    'brightening': 'forsha forsa ujjol glow bright sundor ফর্সা সুন্দর', 'melasma': 'mesta mecheta melasma kalo dag dark spots pigmentation মেস্তা কালো দাগ',
    'oily-skin': 'oily toilakto teltele skin', 'dry-skin': 'dry shushko sushko skin', 'sensitive-skin': 'sensitive skin',
    'open-pores': 'pore pores blackhead', 'sun-tan': 'rode pora tan sunburn', 'dark-circles': 'chokher niche kali dark circle',
    'fine-lines': 'boyosh wrinkle anti aging', 'lips': 'thot thoter lip fata kalo', 'cracked-heels': 'pa fata paa foot',
    'rough-hands': 'hat haat hand', 'body-skin': 'body shorir', 'body-acne': 'pithe bron body acne',
}
KIND_WORDS = [  # a word in the product's English name -> what else people call it
    ('Oil', 'তেল tel tail oil'), ('Shampoo', 'শ্যাম্পু shampu shampo'), ('Conditioner', 'কন্ডিশনার kondishonar'),
    ('Face Wash', 'ফেসওয়াশ ফেইসওয়াশ facewash feswash'), ('Soap', 'সাবান saban shaban soap'), ('Bar', 'সাবান saban shaban soap'),
    ('Cream', 'ক্রিম krim creme'), ('Scrub', 'স্ক্রাব skrab'), ('Toner', 'টোনার'), ('Pack', 'প্যাক pack facepack'),
    ('Mask', 'মাস্ক'), ('Serum', 'সিরাম siram'), ('Gel', 'জেল jel'), ('Lotion', 'লোশন'), ('Sunscreen', 'সানস্ক্রিন sunscream suncream sunblock rod রোদ'),
    ('Saffron', 'জাফরান jafran zafran'), ('Papaya', 'পেঁপে pepe'), ('Neem', 'নিম nim'),
    ('Eye', 'চোখ chokh eye cream'), ('Lip', 'ঠোঁট thot lip balm lipbalm'), ('Foot', 'পা pa paa feet'), ('Hand', 'হাত hat haat'),
    ('Lotion', 'body lotion বডি লোশন'), ('Goat Milk', 'ছাগলের দুধ dudh'), ('Charcoal', 'কয়লা koyla'), ('Mango', 'আম aam'),
    ('Collagen', 'কোলাজেন kolajen'), ('Kojic', 'কোজিক kojik'), ('Ubtan', 'উবটান উপটান uptan holud হলুদ'),
    ('Coffee', 'কফি kofi koffee'), ('BB Cream', 'foundation makeup মেকআপ bibi'), ('Aloevera', 'aloe vera এলোভেরা ঘৃতকুমারী'),
]


def search_words(name, category=''):
    """Everything people might type to find a product, in Bangla, English and Bangla in English letters."""
    words = [name, bn_name(name), category]
    words += [w for part, w in KIND_WORDS if part != 'Oil' and part in name or part == 'Oil' and name.endswith('Oil')]
    concerns = concerns_for(name)
    words += [' '.join((c['bn'], c['en'], CONCERN_WORDS.get(c['slug'], ''))) for c in concerns]
    if BY_KEY.get(key(name), {}).get('category') == HAIR:
        words.append('চুল চুলের chul chuler hair')
    if BY_KEY.get(key(name), {}).get('category') == FACE:
        words.append('মুখ মুখের mukh mukher face')
    return ' '.join(words).lower()


def search_parts(name):
    """Ingredients, looked at only when nothing else matches."""
    parts = TEXTS[name]['parts'] if name in TEXTS else ('', '')
    return f'{parts[0]} {parts[1]}'.replace(',', '').lower()


def _customer_posts():
    """Ready-made customer visuals for the home page: {'reviews': [...], 'parcels': [...]}.
    To add one, put a 4:5 webp in static/img/customers/ and a line in its list.json."""
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'img', 'customers')
    with open(os.path.join(folder, 'list.json'), encoding='utf-8') as f:
        return json.load(f)


CUSTOMER_POSTS = _customer_posts()


def posts_about(name, reviews, limit=4):
    """Customer reviews for a product page: about this product, then this kind of product, then the brand.
    A review of another product is never shown. "about" in list.json holds product names or a category."""
    category = BY_KEY.get(key(name), {}).get('category')
    name = BY_KEY.get(key(name), {}).get('name', name)  # the reviews use the name from the list above
    return ([p for p in reviews if name in p.get('about', [])]
            + [p for p in reviews if category in p.get('about', [])]
            + [p for p in reviews if not p.get('about')])[:limit]
