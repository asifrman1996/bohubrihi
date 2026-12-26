"""Questions people type into Google about a kind of product, with short answers in Bangla and English.

They sit in one fold on the product page. The price question is answered from today's prices.
House rule, as in product_text.py: say how a thing is used, never promise a result.
"""

from product_text import TEXTS

PATCH = (('প্রথমবার ব্যবহারের আগে কী করব?', 'What should I do before the first use?'),
         ('হাতের ভেতরের দিকে অল্প লাগিয়ে একদিন দেখুন। জ্বালা বা চুলকানি না হলে ব্যবহার করুন।',
          'Try a little on the inside of your arm and wait a day. If it does not burn or itch, go ahead.'))

KINDS = {
    'hair-oil': [
        (('চুলে তেল কতক্ষণ রাখতে হয়?', 'How long should hair oil stay on?'),
         ('শ্যাম্পুর আগে অন্তত ৩০ মিনিট রাখুন। স্ক্যাল্প তৈলাক্ত হলে সারা রাত না রাখাই ভালো।',
          'At least 30 minutes before you shampoo. If your scalp is oily, better not to leave it overnight.')),
        (('সপ্তাহে কয়দিন তেল দেব?', 'How many times a week?'),
         ('সপ্তাহে ১-২ দিন দিয়ে শুরু করুন, তারপর চুল শুষ্ক না তৈলাক্ত বুঝে বাড়ান বা কমান।',
          'Start with once or twice a week, then adjust to how dry or oily your hair is.')),
    ],
    'dandruff-oil': [
        (('খুশকি থাকলে কি তেল দেওয়া যায়?', 'Can I oil my hair if I have dandruff?'),
         ('শ্যাম্পুর আগে অল্প সময়ের জন্য দিন, তারপর ভালো করে ধুয়ে ফেলুন। তেল সারা রাত রাখবেন না।',
          'Use it for a short while before shampoo and wash it out well. Do not leave it on overnight.')),
    ],
    'dandruff-shampoo': [
        (('খুশকির শ্যাম্পু সপ্তাহে কয়দিন ব্যবহার করব?', 'How often should I use a dandruff shampoo?'),
         ('সপ্তাহে ২-৩ দিন দিয়ে শুরু করুন। ফেনা কয়েক মিনিট স্ক্যাল্পে রেখে ধুয়ে ফেলুন।',
          'Start with 2-3 times a week. Leave the lather on your scalp for a few minutes, then rinse.')),
        (('কখন ডাক্তার দেখাব?', 'When should I see a doctor?'),
         ('স্ক্যাল্প লাল হয়ে গেলে, ঘা হলে বা কয়েক সপ্তাহেও না কমলে ত্বকের ডাক্তার দেখান।',
          'If your scalp is red or sore, or it has not settled in a few weeks, see a skin doctor.')),
    ],
    'shampoo': [
        (('সপ্তাহে কয়দিন শ্যাম্পু করা উচিত?', 'How often should I shampoo?'),
         ('স্ক্যাল্প তৈলাক্ত হলে বা ঘামলে একদিন পরপর, শুষ্ক চুলে সপ্তাহে ২ দিন যথেষ্ট।',
          'Every other day if your scalp is oily or sweaty. Twice a week is enough for dry hair.')),
        (('শ্যাম্পুর পর কী দেব?', 'What comes after shampoo?'),
         ('চুলের মাঝখান থেকে আগা পর্যন্ত কন্ডিশনার, তারপর হালকা ভেজা চুলে সিরাম।',
          'Conditioner from mid-length to tips, then serum on damp hair.')),
    ],
    'conditioner': [
        (('কন্ডিশনার কি চুলের গোড়ায় দেওয়া যায়?', 'Can conditioner go on the roots?'),
         ('না, মাঝখান থেকে আগা পর্যন্ত দিন। গোড়ায় দিলে চুল চিটচিটে লাগতে পারে।',
          'No, use it from mid-length to tips. On the roots it can leave hair greasy.')),
    ],
    'hair-serum': [
        (('হেয়ার সিরাম কি প্রতিদিন ব্যবহার করা যায়?', 'Can I use hair serum every day?'),
         ('হ্যাঁ, কয়েক ফোঁটা করে। বেশি দিলে চুল ভারী আর তেলতেলে লাগতে পারে।',
          'Yes, a few drops at a time. Too much can make hair heavy and greasy.')),
        (('সিরাম দেওয়ার পর কি চুল ধুতে হয়?', 'Do I rinse it out?'),
         ('না। শ্যাম্পুর পর হালকা ভেজা চুলে দিয়ে রেখে দিন।', 'No. Put it on damp hair after shampoo and leave it in.')),
    ],
    'root-serum': [
        (('সিরাম দেওয়ার পর কি চুল ধুতে হয়?', 'Do I rinse it out?'),
         ('না, গোড়ায় কয়েক ফোঁটা ম্যাসাজ করে রেখে দিন।', 'No. Massage a few drops into the roots and leave it.')),
    ],
    'hair-mask': [
        (('চুলের প্যাক সপ্তাহে কয়দিন দেব?', 'How often should I use a hair pack?'),
         ('সপ্তাহে একদিন দিয়ে শুরু করুন। চুল বেশি রুক্ষ হলে দুই দিন দিতে পারেন।',
          'Start with once a week. Go up to twice if your hair is very rough.')),
    ],
    'face-wash': [
        (('দিনে কয়বার ফেসওয়াশ ব্যবহার করব?', 'How many times a day should I wash my face?'),
         ('সকালে আর রাতে, দিনে দুইবার। বেশি ঘামলে আরেকবার ধুতে পারেন।',
          'Twice a day, morning and night, and once more if you sweat a lot.')),
        (('ফেসওয়াশের পর কী দেব?', 'What comes after face wash?'),
         ('টোনার, তারপর ক্রিম বা জেল। দিনের বেলা সবশেষে সানস্ক্রিন।',
          'Toner, then a cream or gel. In the daytime, sunscreen goes last.')),
        (('ছেলেরা ব্যবহার করতে পারবে?', 'Can men use it?'),
         ('হ্যাঁ, ত্বকের ধরন মিললে ছেলে-মেয়ে সবাই ব্যবহার করতে পারেন।', 'Yes. It is for everyone whose skin type it suits.')),
    ],
    'toner': [
        (('টোনার কখন ব্যবহার করতে হয়?', 'When do I use toner?'),
         ('মুখ ধোয়ার পর, ক্রিম বা সিরামের আগে।', 'After washing your face, before serum or cream.')),
    ],
    'day-cream': [
        (('ক্রিমের আগে না পরে সানস্ক্রিন?', 'Does sunscreen go before or after cream?'),
         ('পরে। দিনের বেলা ক্রিম মিশে গেলে সবশেষে সানস্ক্রিন দিন।',
          'After. In the daytime, let the cream sink in and put sunscreen on last.')),
        PATCH,
    ],
    'night-cream': [
        (('নাইট ক্রিম কখন ব্যবহার করব?', 'When do I use night cream?'),
         ('রাতে মুখ ধুয়ে, ঘুমানোর একটু আগে। সকালে মুখ ধুয়ে সানস্ক্রিন দিন।',
          'At night on a clean face, a little before bed. Wash in the morning and wear sunscreen.')),
        PATCH,
    ],
    'gel': [
        (('জেল কি প্রতিদিন ব্যবহার করা যায়?', 'Can I use the gel every day?'),
         ('হ্যাঁ, পরিষ্কার ত্বকে পাতলা করে।', 'Yes, in a thin layer on clean skin.')),
        PATCH,
    ],
    'eye-gel': [
        (('চোখের নিচে কালি কেন হয়?', 'What causes dark circles?'),
         ('কম ঘুম, চোখ ঘষা, রোদ, অ্যালার্জি বা পারিবারিক কারণে হতে পারে। হঠাৎ হলে বা ফুলে থাকলে ডাক্তার দেখান।',
          'Too little sleep, rubbing your eyes, sun, allergies or family traits. If it came on suddenly or is swollen, see a doctor.')),
    ],
    'face-serum': [
        (('সিরাম আগে, নাকি ক্রিম আগে?', 'Serum first or cream first?'),
         ('আগে সিরাম, তারপর ক্রিম। দিনের বেলা সবশেষে সানস্ক্রিন।', 'Serum first, then cream. In the daytime, finish with sunscreen.')),
        PATCH,
    ],
    'face-pack': [
        (('ফেসপ্যাক মুখে কতক্ষণ রাখতে হয়?', 'How long should a face pack stay on?'),
         ('সাধারণত ১০-১৫ মিনিট। এর বেশি রাখলে ত্বক শুষ্ক আর টানটান লাগতে পারে।',
          'Usually 10-15 minutes. Longer than that can leave skin dry and tight.')),
        (('ফেসপ্যাকের পর কী দেব?', 'What do I put on after a face pack?'),
         ('পরিষ্কার পানিতে ধুয়ে ক্রিম বা জেল দিন। সাবান লাগবে না।', 'Rinse with water, then use a cream or gel. No soap needed.')),
    ],
    'scrub': [
        (('সপ্তাহে কয়দিন স্ক্রাব করা যায়?', 'How often can I use a scrub?'),
         ('সপ্তাহে ১-২ দিন, আলতো করে। এর বেশি করলে ত্বক শুষ্ক হয়ে জ্বালা করতে পারে।',
          'Once or twice a week, gently. More than that can leave skin dry and sore.')),
        (('স্ক্রাবের পর কী দেব?', 'What do I use after a scrub?'),
         ('ধুয়ে ফেলে লোশন বা ক্রিম দিন।', 'Rinse, then use a lotion or cream.')),
    ],
    'sunscreen': [
        (('সানস্ক্রিন কখন ব্যবহার করতে হয়?', 'When do I put on sunscreen?'),
         ('বাইরে যাওয়ার ১৫ মিনিট আগে, ক্রিমের পরে আর মেকআপের আগে।', '15 minutes before you go out, after cream and before make-up.')),
        (('কতক্ষণ পরপর আবার দিতে হয়?', 'How often do I reapply?'),
         ('বাইরে থাকলে ২ ঘণ্টা পরপর, আর ঘামলে বা মুখ ধুলে আবার।', 'Every 2 hours outdoors, and again after sweating or washing.')),
        (('মেঘলা দিনে বা শীতে কি লাগবে?', 'Do I need it on cloudy or winter days?'),
         ('হ্যাঁ, মেঘ থাকলেও রোদের রশ্মি ত্বকে লাগে।', 'Yes. The sun reaches your skin through clouds too.')),
    ],
    'bb-cream': [
        (('বিবি ক্রিমের আগে কী দেব?', 'What goes under BB cream?'),
         ('মুখ ধুয়ে ক্রিম, তারপর সানস্ক্রিন, সবশেষে বিবি ক্রিম।', 'Wash, moisturise, then sunscreen, and BB cream last.')),
    ],
    'lip-scrub': [
        (('লিপ স্ক্রাব সপ্তাহে কয়দিন?', 'How often should I use lip scrub?'),
         ('সপ্তাহে ১-২ দিন। ঠোঁট ফেটে রক্ত বের হলে সেরে ওঠা পর্যন্ত বন্ধ রাখুন।',
          'Once or twice a week. If your lips are cracked and bleeding, wait until they heal.')),
    ],
    'lip-balm': [
        (('লিপ বাম দিনে কয়বার দেব?', 'How often should I use lip balm?'),
         ('ঠোঁট শুকনো লাগলেই, আর ঘুমানোর আগে একবার। জিভ দিয়ে ঠোঁট ভেজালে আরও ফাটে।',
          'Whenever lips feel dry, and once before bed. Licking your lips makes them crack more.')),
    ],
    'body-lotion': [
        (('বডি লোশন কখন ব্যবহার করব?', 'When do I use body lotion?'),
         ('গোসলের পরপর, ত্বক হালকা ভেজা থাকতে।', 'Right after a shower, while your skin is still a little damp.')),
        (('বডি লোশন কি মুখে ব্যবহার করা যায়?', 'Can I use body lotion on my face?'),
         ('না দেওয়াই ভালো। মুখের জন্য আলাদা ক্রিম বা জেল নিন।', 'Better not. Use a cream or gel made for the face.')),
    ],
    'body-wash': [
        (('বডি ওয়াশ কীভাবে ব্যবহার করব?', 'How do I use a body wash?'),
         ('ভেজা শরীরে হাতে বা লুফায় ফেনা করে লাগান, তারপর ধুয়ে লোশন দিন।', 'Lather on wet skin with your hands or a loofah, rinse, then use lotion.')),
    ],
    'hand-cream': [
        (('হ্যান্ড ক্রিম কখন দেব?', 'When do I use hand cream?'),
         ('হাত ধোয়া বা বাসন মাজার পর, আর রাতে ঘুমানোর আগে।', 'After washing your hands or the dishes, and before bed.')),
    ],
    'foot': [
        (('পা ফাটলে কীভাবে যত্ন নেব?', 'How do I care for cracked heels?'),
         ('রাতে কুসুম গরম পানিতে ১০ মিনিট পা ভিজিয়ে মুছে ক্রিম দিন, তারপর সুতি মোজা পরে ঘুমান।',
          'At night, soak your feet in warm water for 10 minutes, dry them, put on cream and sleep in cotton socks.')),
        (('কখন ডাক্তার দেখাব?', 'When should I see a doctor?'),
         ('ফাটা গভীর হলে, রক্ত বের হলে বা ডায়াবেটিস থাকলে ডাক্তার দেখান।', 'If the cracks are deep or bleeding, or if you have diabetes.')),
    ],
    'soap': [
        (('এই সাবান কি মুখে ব্যবহার করা যায়?', 'Can I use this soap on my face?'),
         ('হ্যাঁ, মুখে আর শরীরে। মুখ বেশি শুষ্ক হলে মুখে ফেসওয়াশ নিন, আর ধোয়ার পর ক্রিম দিন।',
          'Yes, on face and body. If your face is very dry, use a face wash there instead, and always follow with cream.')),
        (('হাতে তৈরি সাবান কীভাবে রাখলে বেশিদিন যায়?', 'How do I make a handmade bar last?'),
         ('পানি জমে না এমন শুকনো জায়গায় রাখুন, আর ছোট টুকরো করে ব্যবহার করুন।', 'Keep it on a dry, draining dish, and use a small piece at a time.')),
    ],
}

SPECIAL = {'Thick Root Serum': 'root-serum', 'Cheek Serum': 'face-serum', 'Brightening Serum': 'face-serum', 'Vitamin Glow Shot': 'face-serum', 'Eye Gel': 'eye-gel',
           'Lip Scrub': 'lip-scrub', 'Lip Soother': 'lip-balm', 'Hand Cream': 'hand-cream', 'Foot Cream': 'foot', 'Foot Revive': 'foot',
           'Silk Lotion': 'body-lotion', 'Saffron Body Wash': 'body-wash', 'Sunscreen': 'sunscreen', 'Sunshine BB Cream': 'bb-cream',
           'Anti-Dandruff Oil': 'dandruff-oil', 'Anti-Dandruff Shampoo': 'dandruff-shampoo', 'Ultra Hydrating Night Cream': 'night-cream',
           'Hair Emergency Gel': '', 'Hair Mist': '', 'Glow Silk Cream': '', 'Mite Cream': '', 'Brightening Boost': 'face-pack',
           'De-Tan Pack': 'face-pack', 'Hair Spa Mask': 'hair-mask', 'Hair Talc Pack': 'hair-mask', 'Frizz Fighter': 'hair-serum'}
ENDINGS = [('Hair Oil', 'hair-oil'), ('Shampoo', 'shampoo'), ('Conditioner', 'conditioner'), ('Hair Serum', 'hair-serum'), ('Face Wash', 'face-wash'),
           ('Toner', 'toner'), ('Face Pack', 'face-pack'), ('Mask', 'face-pack'), ('Scrub', 'scrub'), ('Gel', 'gel'),
           ('Cream', 'day-cream'), ('Nectar', 'day-cream'), ('Soap', 'soap'), ('Bar', 'soap')]


def kind(name):
    if name in SPECIAL:
        return SPECIAL[name]
    found = next((k for end, k in ENDINGS if name.endswith(end)), '')
    if found == 'day-cream' and name in TEXTS and 'night' in TEXTS[name]['use'][1].lower():
        return 'night-cream'
    return found


def questions(name, shown_name, sizes, fees, cod_percent, lang):
    """[(question, answer)] for a product page. sizes: [(label, price)], fees: the delivery charges in taka."""
    i = lang == 'en'
    each = ', '.join(f'{label} ৳{price:,.0f}' if label else f'৳{price:,.0f}' for label, price in sizes)
    low, high = min(fees), max(fees)
    bn_cod, en_cod = (f', সাথে {cod_percent}% ক্যাশ অন ডেলিভারি চার্জ', f', plus a {cod_percent}% cash on delivery charge') if cod_percent else ('', '')
    price = ((f'{shown_name}-এর দাম কত?', f'{each}। ডেলিভারি ৳{low} থেকে ৳{high}{bn_cod}। টাকা দেবেন পার্সেল হাতে পেয়ে।'),
             (f'What is the price of {shown_name} in Bangladesh?', f'{each}. Delivery is ৳{low} to ৳{high}{en_cod}. You pay when the parcel arrives.'))[i]
    return [price] + [(q[i], a[i]) for q, a in KINDS.get(kind(name), [])]
