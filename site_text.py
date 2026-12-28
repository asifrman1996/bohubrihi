"""Help pages and other stored texts, in both languages.

The Bangla is what the database holds (sync_catalog.py puts it there). Visitors reading in
English get the English below for as long as the stored text is still this Bangla. Anything
rewritten in the admin is shown as written, to everyone.
"""

_CHAT = 'https://m.me/bohubrihicosmeticsofficial1908'

TITLES = {
    'shipping': ('ডেলিভারি', 'Delivery'),
    'returns': ('ফেরত ও বদল', 'Returns'),
    'faq': ('সাধারণ প্রশ্ন', 'Common questions'),
    'privacy': ('আপনার তথ্য ও কুকি', 'Privacy and cookies'),
    'about': ('আমাদের কথা', 'About us'),
}

PAGES = {
    'about': '''<p lang="bn">বহুব্রীহি অর্গানিকস বাংলাদেশের স্কিনকেয়ার ও হেয়ারকেয়ার ব্র্যান্ড। ত্বক, চুল আর শরীরের যত্নে আমাদের আছে ৬০টির বেশি প্রোডাক্ট, সবই হাতে তৈরি।</p>
<h2 lang="bn">প্রতিটি সমস্যার জন্য আলাদা যত্ন</h2><p lang="bn">ব্রণ, মেছতা, খুশকি, চুল পড়া বা রুক্ষ ত্বক, যে সমস্যাই হোক, তার জন্য মানানসই প্রোডাক্ট একসাথে সাজানো আছে। <a href="/shop">সব প্রোডাক্ট দেখুন</a>।</p>
<h2 lang="bn">পরামর্শ নিয়ে বেছে নিন</h2><p lang="bn">আপনার ত্বক বা চুলের ধরন জানিয়ে <a href="https://m.me/bohubrihicosmeticsofficial1908" target="_blank" rel="noopener">মেসেঞ্জারে লিখুন</a>। আমাদের টিম আপনার জন্য মানানসই প্রোডাক্ট বেছে দেবে।</p>
<h2 lang="bn">সারা দেশে ডেলিভারি</h2><p lang="bn">দেশের যেকোনো জায়গা থেকে অর্ডার করুন, পার্সেল হাতে পেয়ে টাকা দিন। <a href="/customers">কাস্টমারদের রিভিউ দেখুন</a>।</p>''',
    'shipping': '''<p lang="bn">পার্সেল সাধারণত ঢাকায় ২-৪ দিনে এবং ঢাকার বাইরে ৩-৬ দিনে পৌঁছায়। আমরা Steadfast কুরিয়ারে পাঠাই।</p>
<p lang="bn">ডেলিভারির সময় ফোন খোলা রাখুন। পার্সেল মিস হলে আবার পাঠাতে ডেলিভারি চার্জ আবার লাগবে।</p>''',
    'returns': '''<h2 lang="bn">কিছু ভাঙা বা কম পেলে</h2><p lang="bn">আমাদের মেসেঞ্জারে জানান। পার্সেল খোলার সময় ভিডিও করে রাখুন, আর জানানোর সময় সেই ভিডিওটা দিন।</p>
<h2 lang="bn">অর্ডার বদলাতে চাইলে</h2><p lang="bn">পাঠানোর আগে আমরা যোগাযোগ করে অর্ডার কনফার্ম করি। তখন প্রোডাক্ট, সাইজ বা ঠিকানা বদলাতে পারবেন।</p>
<p lang="bn">কনফার্ম হয়ে যাওয়ার পর বাতিল, ফেরত বা বদল করা যায় না।</p>''',
    'faq': '''<h2 lang="bn">প্রথমবার ব্যবহারের আগে কী করব?</h2><p lang="bn">হাতের ভেতরের দিকে অল্প লাগিয়ে দেখে তারপর ব্যবহার করুন।</p>
<h2 lang="bn">ছেলেরা ব্যবহার করতে পারবে?</h2><p lang="bn">হ্যাঁ, সব প্রোডাক্ট ছেলে-মেয়ে সবাই ব্যবহার করতে পারেন।</p>
<h2 lang="bn">গর্ভবতী বা বুকের দুধ খাওয়ালে?</h2><p lang="bn"><b>গর্ভাবস্থায় রেডিয়েন্স নেক্টার (Radiance Nectar) ব্যবহার করবেন না।</b> অন্যগুলো ব্যবহারের আগে ডাক্তারের সাথে কথা বলে নিন। বাচ্চাদের জন্যও আগে ডাক্তারকে জিজ্ঞেস করুন।</p>
<h2 lang="bn">কোনটা আমার লাগবে বুঝতে পারছি না</h2><p lang="bn">হোম পেজে আপনার সমস্যাটা বেছে নিন, অথবা মেসেঞ্জারে লিখুন, আমরা সাজিয়ে দেব।</p>''',
    'privacy': f'''<h2 lang="bn">সাইট চলার জন্য যা লাগে</h2><p lang="bn">আপনার কার্ট আর বেছে নেওয়া ভাষা আপনার নিজের ফোন বা কম্পিউটারে সেভ থাকে। লগইন করলে বা অর্ডার দিলে একটা ছোট কুকি সেভ হয়, যাতে আপনি নিজের অর্ডারটা দেখতে পারেন। এগুলো বন্ধ করা যায় না।</p>
<h2 lang="bn">পরেরবার সহজ করতে</h2><p lang="bn">সম্প্রতি দেখা প্রোডাক্ট, শেষ অর্ডারে কী নিয়েছিলেন, আর অর্ডারের সময় দেওয়া নাম, নম্বর, ঠিকানা ও ইমেইল আপনার এই ফোন বা কম্পিউটারে সেভ থাকে, যাতে আবার লিখতে না হয়। অন্য কেউ ফোনটা ব্যবহার করলে অর্ডারের পেজে "আপনি নন? মুছে দিন" চাপলেই এগুলো মুছে যাবে।</p>
<h2 lang="bn">অর্ডার দিলে আমরা যা রাখি</h2><p lang="bn">আপনার নাম, মোবাইল নম্বর, ঠিকানা আর কী অর্ডার করেছেন। ইমেইল বা নোট দিলে সেটাও। এগুলো দিয়ে আমরা অর্ডার কনফার্ম করি আর কুরিয়ারে পার্সেল পাঠাই। ওয়েবসাইটে কার্ড বা ব্যাংকের কোনো তথ্য নেওয়া হয় না।</p>
<h2 lang="bn">একাউন্ট খুললে</h2><p lang="bn">আপনার নাম আর ইমেইল রাখি। পাসওয়ার্ড এমনভাবে রাখা হয় যে আমরাও সেটা দেখতে পাই না।</p>
<h2 lang="bn">Facebook আর Google</h2><p lang="bn"><b>Facebook Pixel:</b> আপনি কোন প্রোডাক্ট দেখেছেন, কার্টে কী রেখেছেন আর কী অর্ডার করেছেন তা Facebook জানতে পারে। ফর্মে নাম, নম্বর, ইমেইল বা জেলা লিখলে Facebook সেটা সরাসরি না নিয়ে কোড বানিয়ে (hash করে) নিতে পারে, যাতে আপনার Facebook একাউন্টের সাথে মেলাতে পারে। এতে আমাদের বিজ্ঞাপন কেমন চলছে বোঝা যায়, আর Facebook আপনাকে আমাদের বিজ্ঞাপন দেখাতে পারে।</p>
<p lang="bn"><b>Google Analytics:</b> কতজন এসেছেন, কোথা থেকে এসেছেন, কোন পেজ আর প্রোডাক্ট দেখেছেন, কী খুঁজেছেন আর অর্ডারের কোন ধাপ পর্যন্ত গেছেন তা বোঝা যায়। আপনার নাম, নম্বর বা ঠিকানা আমরা Google Analytics-এ পাঠাই না।</p>
<p lang="bn"><b>আমাদের নিজের হিসাব:</b> কোন পেজ খোলা হয়, কতক্ষণ আর কতটুকু পড়া হয়, কোথায় চাপ দেওয়া হয়, কী খোঁজা হয়, ফোন না কম্পিউটার থেকে, আগে এসেছেন কি না আর অর্ডারের কোন ধাপে মানুষ থেমে যান, তা আমরা নিজেরাও গুনি। আপনার ফোনে একটা এলোমেলো কোড সেভ থাকে, তাতে নাম, নম্বর বা ঠিকানা থাকে না। নিচের বাটনে ট্র্যাকিং বন্ধ করলে এটাও বন্ধ হয়।</p>
<h2 lang="bn">নিজের তথ্য নিয়ে কিছু বলতে চাইলে</h2><p lang="bn">আপনার তথ্য দেখতে, ঠিক করতে বা মুছতে চাইলে <a href="{_CHAT}" target="_blank" rel="noopener">মেসেঞ্জারে লিখুন</a>।</p>''',
}

# Earlier versions of these texts. A page that still has one is updated when the server starts;
# a page that was edited in the admin is left alone.
OLD_PAGES = {'e4ec872897bf', 'c0fd27f65357',  # privacy, before our own visit count and before it said how long pages are read
             'c206574c9f18'}  # faq, before the Radiance Nectar warning

PAGES_EN = {
    'about': '''<p>Bohubrihi Organics is a Bangladeshi skincare and haircare brand. Our range has more than 60 products for skin, hair and body, all made by hand.</p>
<h2>Care for each concern</h2><p>Acne, melasma, dandruff, hair fall or rough skin: the products that suit each one are grouped together, so choosing is simple. <a href="/shop">See all products</a>.</p>
<h2>Advice before you buy</h2><p>Tell us your skin or hair type <a href="https://m.me/bohubrihicosmeticsofficial1908" target="_blank" rel="noopener">on Messenger</a> and our team will recommend the right products for you.</p>
<h2>Delivery all over Bangladesh</h2><p>Order from anywhere in the country and pay when the parcel is in your hands. <a href="/customers">Read our customer reviews</a>.</p>''',
    'shipping': '''<p>Parcels usually arrive in 2-4 days in Dhaka and 3-6 days outside Dhaka. We send them with Steadfast courier.</p>
<p>Please keep your phone on around delivery time. If a parcel is missed, sending it again costs the delivery charge again.</p>''',
    'returns': '''<h2>Something broken or missing?</h2><p>Tell us on Messenger. Film the parcel as you open it and send us that video.</p>
<h2>Want to change your order?</h2><p>We contact you to confirm before we send anything. You can change the product, size or address then.</p>
<p>Once an order is confirmed it can't be cancelled, returned or exchanged.</p>''',
    'faq': '''<h2>What should I do before using something for the first time?</h2><p>Try a little on the inside of your arm first, then use it.</p>
<h2>Can men use these?</h2><p>Yes, every product is for everyone.</p>
<h2>Pregnant or breastfeeding?</h2><p><b>Do not use Radiance Nectar during pregnancy.</b> Please talk to your doctor before using anything else. Ask a doctor first for children too.</p>
<h2>Not sure what you need?</h2><p>Choose your concern on the home page, or message us and we'll put a routine together for you.</p>''',
    'privacy': f'''<h2>What the site needs to work</h2><p>Your cart and the language you chose are saved on your own phone or computer. When you log in or order, a small cookie is saved so you can see your own order. These can't be switched off.</p>
<h2>To save you time next visit</h2><p>Products you viewed recently, what you last ordered, and the name, number, address and email you gave are saved on this phone or computer, so you don't have to type them again. If someone else uses it, tap "Not you? Clear" on the order page and they are removed.</p>
<h2>What we keep when you order</h2><p>Your name, mobile number, address and what you ordered, plus your email or note if you give one. We use these to confirm the order and send the parcel by courier. The website never asks for card or bank details.</p>
<h2>If you open an account</h2><p>We keep your name and email. Your password is stored in a way that even we can't read.</p>
<h2>Facebook and Google</h2><p><b>Facebook Pixel:</b> Facebook can learn which products you viewed, what you put in your cart and what you ordered. If you type a name, number, email or district into a form, Facebook may take it as a scrambled code (a hash), not as you typed it, to match it with your Facebook account. This tells us how our ads are doing and lets Facebook show you our ads.</p>
<p><b>Google Analytics:</b> we see how many people came, from where, which pages and products they viewed, what they searched for and how far they got in ordering. We don't send your name, number or address to Google Analytics.</p>
<p><b>Our own count:</b> we also count which pages are opened, how long and how far they are read, what is tapped, what is searched for, whether it is a phone or a computer, whether you have been here before, and where people stop while ordering. A random code is saved on your phone for this, with no name, number or address in it. Switching tracking off below stops this too.</p>
<h2>Questions about your data</h2><p>To see, correct or delete your data, <a href="{_CHAT}" target="_blank" rel="noopener">message us</a>.</p>''',
}

ANNOUNCEMENT = 'Cash on delivery all over Bangladesh'

PRODUCT_FAQS = [
    ('আমার ত্বকে মানাবে কি না বুঝব কীভাবে?',
     'নতুন প্রোডাক্ট আগে হাতের ভেতরের দিকে অল্প লাগিয়ে দেখুন। জ্বালা বা চুলকানি হলে ব্যবহার করবেন না। '
     'গর্ভবতী, বুকের দুধ খাওয়ান বা বাচ্চার জন্য নিতে চাইলে আগে ডাক্তারের সাথে কথা বলুন।'),
    ('ডেলিভারি পেতে কত দিন লাগে?',
     'সাধারণত ঢাকায় ২-৪ দিন, ঢাকার বাইরে ৩-৬ দিন।'),
]

# Stored text -> (Bangla, English), for short texts that live in the database.
KNOWN = {
    ANNOUNCEMENT: ('সারা দেশে ক্যাশ অন ডেলিভারি', ANNOUNCEMENT),
    PRODUCT_FAQS[0][0]: (PRODUCT_FAQS[0][0], 'How do I know if it will suit my skin?'),
    PRODUCT_FAQS[0][1]: (PRODUCT_FAQS[0][1],
                         "Try a little on the inside of your arm first. If it burns or itches, don't use it. "
                         'If you are pregnant, breastfeeding or buying for a child, ask a doctor first.'),
    PRODUCT_FAQS[1][0]: (PRODUCT_FAQS[1][0], 'How long does delivery take?'),
    PRODUCT_FAQS[1][1]: (PRODUCT_FAQS[1][1], 'Usually 2-4 days in Dhaka and 3-6 days outside Dhaka.'),
}


def local(stored, lang):
    """A short stored text in the visitor's language, if we have it."""
    pair = KNOWN.get((stored or '').strip())
    return pair[lang == 'en'] if pair else stored


def page_body(slug, stored, lang):
    if lang == 'en' and slug in PAGES_EN and (stored or '').strip() == PAGES[slug].strip():
        return PAGES_EN[slug]
    return stored


def page_title(slug, stored, lang):
    return TITLES[slug][lang == 'en'] if slug in TITLES else stored
