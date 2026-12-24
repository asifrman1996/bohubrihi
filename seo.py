"""What search engines and Facebook read: page addresses, short texts and product data.

Each page has two addresses, one per language: /shop is Bangla and /en/shop is English. Without the
second one Google would only ever see the Bangla shop, because it does not tell us a language.
"""
import re
from html import unescape

SITE = 'https://www.bohubrihiorganics.com'
BRAND = 'Bohubrihi Organics'
# Pages with nothing for a searcher.
PRIVATE = {'cart', 'checkout', 'order_success', 'store_login', 'store_register', 'store_account'}

# One line for each concern and category, shown under the heading and in search results.
INTRO = {
    'hair-fall': ('চুল পড়লে যে তেল, শ্যাম্পু আর প্যাক দিয়ে যত্ন নিতে পারেন।', 'Oils, shampoos and packs to care for hair that sheds a lot.'),
    'rough-hair': ('রুক্ষ চুল নরম রাখতে তেল, শ্যাম্পু, কন্ডিশনার আর সিরাম।', 'Oil, shampoo, conditioner and serum for hair that feels rough.'),
    'dandruff': ('খুশকির জন্য তেল আর শ্যাম্পু, একসাথে ব্যবহার করা যায়।', 'An oil and a shampoo for dandruff, made to be used together.'),
    'frizzy-hair': ('উড়ু উড়ু চুল গুছিয়ে রাখতে।', 'To keep flyaway hair in place.'),
    'split-ends': ('আগা ফাটা চুলের জন্য তেল, সিরাম আর মাস্ক।', 'Oils, serums and masks for dry, split ends.'),
    'thin-hair': ('পাতলা চুলের রোজকার যত্ন।', 'Everyday care for thin hair.'),
    'oily-scalp': ('যে স্ক্যাল্প তাড়াতাড়ি তেলতেলে হয়ে যায়, তার জন্য।', 'For a scalp that gets greasy quickly.'),
    'dull-hair': ('নিষ্প্রাণ চুলে একটু ঝলমলে ভাব আনতে।', 'To bring some shine to tired-looking hair.'),
    'acne': ('ব্রণ হয় এমন ত্বকের জন্য ফেসওয়াশ, টোনার, সাবান আর প্যাক।', 'Face wash, toner, soap and a pack for skin that breaks out.'),
    'acne-marks': ('ব্রণের দাগ আছে এমন ত্বকের যত্ন।', 'Care for skin with marks left by acne.'),
    'brightening': ('ক্লান্ত, মলিন ত্বকের জন্য ক্রিম, সিরাম, ফেসওয়াশ আর সাবান।', 'Creams, serums, face washes and soaps for tired, dull skin.'),
    'melasma': ('মেছতা আছে এমন ত্বকের যত্ন। সাথে রোজ সানস্ক্রিন রাখুন।', 'Care for skin with melasma. Wear sunscreen every day too.'),
    'oily-skin': ('তেলতেলে ত্বকের জন্য ফেসওয়াশ, মাস্ক, স্ক্রাব আর সাবান।', 'Face wash, mask, scrub and soap for oily skin.'),
    'dry-skin': ('টানটান, খসখসে ত্বকের জন্য ক্রিম, ফেসওয়াশ আর সাবান।', 'Creams, face washes and soaps for tight, flaky skin.'),
    'sensitive-skin': ('সহজে জ্বালা করে এমন ত্বকের জন্য। আগে হাতে একটু লাগিয়ে দেখে নিন।', 'For skin that reacts easily. Try a little on your arm first.'),
    'open-pores': ('বড় লোমকূপ চোখে পড়ে এমন ত্বকের জন্য।', 'For skin where the pores show.'),
    'sun-tan': ('রোদে ঘোরাঘুরির পর ত্বকের যত্ন।', 'Skin care for after days in the sun.'),
    'dark-circles': ('চোখের নিচের ত্বকের জন্য।', 'For the skin under your eyes.'),
    'fine-lines': ('বয়সের ছাপ পড়া ত্বকের জন্য জেল, সিরাম আর সাবান।', 'Gel, serum and soap for skin with fine lines.'),
    'lips': ('ফাটা ঠোঁটের জন্য স্ক্রাব আর বাম।', 'A scrub and a balm for chapped lips.'),
    'cracked-heels': ('ফাটা গোড়ালি আর ক্লান্ত পায়ের জন্য।', 'For cracked heels and tired feet.'),
    'rough-hands': ('সারাদিন কাজ করা হাতের জন্য।', 'For hands that work all day.'),
    'body-skin': ('রুক্ষ শরীরের জন্য স্ক্রাব, লোশন, বডি ওয়াশ আর সাবান।', 'Scrub, lotion, body wash and soap for rough skin.'),
    'body-acne': ('পিঠে বা শরীরে ব্রণ হলে গোসলের সাবান।', 'Bath soaps for when your back or body breaks out.'),

    'soaps': ('হাতে তৈরি সাবান, মুখ আর শরীরের জন্য।', 'Handmade soap bars for face and body.'),
    'face-care': ('ফেসওয়াশ, টোনার, সিরাম, ক্রিম, প্যাক আর সানস্ক্রিন।', 'Face wash, toner, serum, cream, packs and sunscreen.'),
    'hair-care': ('তেল, শ্যাম্পু, প্যাক আর সিরাম।', 'Oils, shampoos, packs and serums.'),
    'body-care': ('স্ক্রাব, লোশন আর হাত-পায়ের যত্ন।', 'Scrubs, lotion, and care for hands and feet.'),
}


def intro(slug, lang):
    return INTRO.get(slug, ('', ''))[lang == 'en']


def plain(html, limit=155):
    """The opening of a page body as text (what comes before its first heading), cut at a word."""
    def words(part):
        return re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>', ' ', part))).strip()
    text = words((html or '').split('<h2')[0]) or words(html or '')
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(' ', 1)[0].rstrip(' ,;।.') + '…'


def address(path, lang='bn', query=''):
    if lang == 'en':
        path = '/en' + path
    return SITE + path + query


def full(url):
    return url if url.startswith('http') else SITE + url


def breadcrumbs(*steps):
    """steps: (name, address)"""
    return {'@context': 'https://schema.org', '@type': 'BreadcrumbList',
            'itemListElement': [{'@type': 'ListItem', 'position': i, 'name': name, 'item': url}
                                for i, (name, url) in enumerate(steps, 1)]}


# As on the Returns page: a confirmed order can't be returned. Broken or missing items are sorted out on Messenger.
NO_RETURNS = {'@type': 'MerchantReturnPolicy', 'applicableCountry': 'BD', 'returnPolicyCountry': 'BD',
              'returnPolicyCategory': 'https://schema.org/MerchantReturnNotPermitted',
              'merchantReturnLink': SITE + '/returns'}


def delivery(charge):
    """What Google shows about delivery: the highest charge, so nobody pays more than it said. 2 to 6 days in all."""
    days = lambda low, high: {'@type': 'QuantitativeValue', 'minValue': low, 'maxValue': high, 'unitCode': 'DAY'}
    return {'@type': 'OfferShippingDetails', 'shippingRate': {'@type': 'MonetaryAmount', 'value': charge, 'currency': 'BDT'},
            'shippingDestination': {'@type': 'DefinedRegion', 'addressCountry': 'BD'},
            'deliveryTime': {'@type': 'ShippingDeliveryTime', 'handlingTime': days(1, 1), 'transitTime': days(1, 5)}}


def shop_data(profiles):
    return {'@context': 'https://schema.org', '@type': 'OnlineStore', '@id': SITE + '/#shop', 'name': BRAND,
            'alternateName': ['বহুব্রীহি', 'Bohubrihi', 'বহুব্রীহি অর্গানিকস'], 'url': SITE + '/',
            'logo': SITE + '/static/img/app-512.png', 'image': SITE + '/static/img/share.jpg',
            'areaServed': {'@type': 'Country', 'name': 'Bangladesh'}, 'currenciesAccepted': 'BDT',
            'paymentAccepted': 'Cash on delivery', 'hasMerchantReturnPolicy': NO_RETURNS, 'sameAs': [p for p in profiles if p]}


def product_data(name, other_name, text, images, price, in_stock, url, category, reviews=(), size='', delivery_charge=None):
    data = {'@context': 'https://schema.org', '@type': 'Product', 'name': name, 'sku': url.rsplit('/', 1)[1],
            'brand': {'@type': 'Brand', 'name': 'Bohubrihi'}, 'category': category, 'url': url,
            'offers': {'@type': 'Offer', 'price': int(price), 'priceCurrency': 'BDT', 'url': url,
                       'itemCondition': 'https://schema.org/NewCondition',
                       'availability': 'https://schema.org/' + ('InStock' if in_stock else 'OutOfStock'),
                       'seller': {'@id': SITE + '/#shop'}}}
    data['offers']['hasMerchantReturnPolicy'] = NO_RETURNS
    if delivery_charge is not None:
        data['offers']['shippingDetails'] = delivery(delivery_charge)
    if other_name:
        data['alternateName'] = other_name
    if text:
        data['description'] = text
    if images:
        data['image'] = [full(i) for i in images]
    if size:
        data['size'] = size
    if reviews:  # only reviews written on this page
        data['aggregateRating'] = {'@type': 'AggregateRating', 'reviewCount': len(reviews),
                                   'ratingValue': round(sum(r.rating for r in reviews) / len(reviews), 1)}
        data['review'] = [{'@type': 'Review', 'author': {'@type': 'Person', 'name': r.customer_name},
                           'datePublished': r.created_at.strftime('%Y-%m-%d'), 'reviewBody': r.comment or '',
                           'reviewRating': {'@type': 'Rating', 'ratingValue': r.rating}} for r in reviews[:10]]
    return data


class EnglishAddresses:
    """Serves /en/shop as /shop in English. Links made with url_for then keep the /en by themselves."""
    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        path = environ.get('PATH_INFO', '')
        if path == '/en' or path.startswith('/en/'):
            rest = path[3:] or '/'
            if not rest.startswith(('/admin', '/static', '/en')):
                environ['SCRIPT_NAME'] = environ.get('SCRIPT_NAME', '') + '/en'
                environ['PATH_INFO'] = rest
        return self.wsgi_app(environ, start_response)
