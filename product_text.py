"""Product texts in Bangla and English, short on purpose: one friendly line, one line on what
it is and who it is for, how to use it, and the ingredients in their own fold.

Facts come from the shop's own older texts, the moderators' Suggestion Guide and saved replies.
House rule: say what a product can be used for, never promise a result.

The Bangla goes into the database (sync_catalog.py). A visitor reading in English sees the
English from here for as long as the database text is still this Bangla; once someone rewrites
a product in the admin, everyone sees what they wrote.
"""
import hashlib
import re

# English ingredient name -> Bangla
ING = {
    'Aloe vera': 'অ্যালোভেরা', 'Coconut oil': 'নারকেল তেল', 'Coconut extract': 'নারকেলের নির্যাস',
    'Virgin coconut oil': 'ভার্জিন নারকেল তেল', 'Olive oil': 'অলিভ অয়েল', 'Almond oil': 'কাঠবাদামের তেল', 'Almond': 'কাঠবাদাম',
    'Castor oil': 'ক্যাস্টর অয়েল', 'Argan oil': 'আরগান অয়েল', 'Jojoba oil': 'জোজোবা অয়েল', 'Sunflower seed oil': 'সূর্যমুখীর তেল',
    'Black seed oil': 'কালোজিরার তেল', 'Neem oil': 'নিম তেল', 'Tea tree oil': 'টি-ট্রি অয়েল', 'Orange peel oil': 'কমলার খোসার তেল',
    'Rose oil': 'গোলাপের তেল', 'Oregano oil': 'অরিগানো অয়েল', 'Lavender oil': 'ল্যাভেন্ডার অয়েল', 'Essential oils': 'এসেনশিয়াল অয়েল',
    'Mineral oil': 'মিনারেল অয়েল', 'Lanolin oil': 'ল্যানোলিন অয়েল', 'Shea butter': 'শিয়া বাটার', 'Cocoa butter': 'কোকো বাটার',
    'Beeswax': 'মৌচাকের মোম', 'Glycerin': 'গ্লিসারিন', 'Vitamin E': 'ভিটামিন ই', 'Vitamin C': 'ভিটামিন সি', 'Vitamins': 'ভিটামিন',
    'Niacinamide': 'নায়াসিনামাইড', 'Hyaluronic acid': 'হায়ালুরোনিক অ্যাসিড', 'Kojic acid': 'কোজিক অ্যাসিড',
    'Glutathione': 'গ্লুটাথায়ন', 'Salicylic blend': 'স্যালিসাইলিক ব্লেন্ড', 'Keratin protein': 'কেরাটিন প্রোটিন',
    'Milk protein': 'মিল্ক প্রোটিন', 'Saffron': 'জাফরান', 'Turmeric': 'হলুদ', 'Neem': 'নিম', 'Tea tree': 'টি-ট্রি',
    'Rosemary': 'রোজমেরি', 'Green tea': 'গ্রিন টি', 'Lemon': 'লেবু', 'Orange': 'কমলা', 'Orange peel': 'কমলার খোসা',
    'Papaya': 'পেঁপে', 'Banana': 'কলা', 'Carrot': 'গাজর', 'Potato': 'আলু', 'Beetroot': 'বিটরুট', 'Cucumber': 'শসা',
    'Apricot': 'এপ্রিকট', 'Honey': 'মধু', 'Milk': 'দুধ', 'Goat milk': 'ছাগলের দুধ', 'Yogurt': 'দই', 'Sugar': 'চিনি',
    'Oatmeal': 'ওটমিল', 'Gram flour': 'বেসন', 'Sandalwood': 'চন্দন', 'Licorice': 'যষ্টিমধু', 'Mulberry root': 'তুঁত গাছের মূল',
    'Rose petal': 'গোলাপের পাপড়ি', 'Rose water': 'গোলাপজল', 'Rose extract': 'গোলাপের নির্যাস', 'Amla': 'আমলকী',
    'Shikakai': 'শিকাকাই', 'Fenugreek': 'মেথি', 'Hibiscus': 'জবা ফুল', 'Flaxseed': 'তিসি', 'Black seed': 'কালোজিরা',
    '30 fermented herbal extracts': '৩০টি ফার্মেন্টেড ভেষজ নির্যাস', 'Botanical extracts': 'উদ্ভিদের নির্যাস',
    'Multani mati': 'মুলতানি মাটি', 'Kaolin clay': 'কেওলিন ক্লে', 'Activated charcoal': 'অ্যাক্টিভেটেড চারকোল', 'Charcoal': 'চারকোল',
    'Zinc oxide': 'জিংক অক্সাইড', 'Mineral pigments': 'মিনারেল পিগমেন্ট', 'Coffee': 'কফি', 'Menthol': 'মেনথল', 'Mint': 'পুদিনা',
    'Camphor': 'কর্পূর', 'Witch hazel': 'উইচ হ্যাজেল', 'Apple cider vinegar': 'আপেল সিডার ভিনেগার', 'Rock salt': 'রক সল্ট',
    'SPF filter': 'এসপিএফ ফিল্টার', 'Cyclopentasiloxane': 'সাইক্লোপেন্টাসিলোক্সেন', 'Dimethiconol': 'ডাইমেথিকোনল',
    'Fragrance': 'সুগন্ধি',
}

ASK = ('কীভাবে ব্যবহার করবেন জানতে মেসেঞ্জারে লিখুন, আমরা বলে দেব।', 'Message us and we will tell you how to use it.')
SOAP = ('ভেজা ত্বকে ফেনা করে আলতো করে লাগান, তারপর পানি দিয়ে ধুয়ে ফেলুন। সাবানটা শুকনো জায়গায় রাখুন।',
        'Lather on wet skin, massage gently and rinse off. Keep the bar somewhere dry.')
WASH = ('মুখ ভিজিয়ে অল্প ফেসওয়াশ আলতো করে লাগান, তারপর পানি দিয়ে ধুয়ে ফেলুন।',
        'Wet your face, massage in a small amount and rinse off.')
FACE = ('পরিষ্কার মুখে অল্প নিয়ে আলতো করে লাগান।', 'Smooth a little over a clean face.')
NIGHT = ('রাতে মুখ ধুয়ে অল্প নিয়ে আলতো করে লাগান।', 'At night, smooth a little over a clean face.')
SHAMPOO = ('চুল ভিজিয়ে আঙুলের ডগা দিয়ে স্ক্যাল্পে ম্যাসাজ করুন, তারপর ভালো করে ধুয়ে ফেলুন।',
           'Wet your hair, massage into the scalp with your fingertips, then rinse well.')
OIL = ('শ্যাম্পুর অন্তত ৩০ মিনিট আগে স্ক্যাল্পে আর চুলে লাগিয়ে আলতো করে ম্যাসাজ করুন।',
       'Massage into your scalp and hair at least 30 minutes before you shampoo.')
SCRUB = ('ভেজা ত্বকে আলতো করে ঘষে ধুয়ে ফেলুন।', 'Rub gently over wet skin, then rinse.')
NO_RUB = ('ব্রণ বা কাটা জায়গায় ঘষবেন না।', 'Do not rub over pimples or cuts.')


def _t(hook, about, use=ASK, parts='', care=None):
    """hook, about, use and care are (Bangla, English); parts are ING names, separated by commas."""
    names = [p.strip() for p in parts.split(',') if p.strip()]
    return dict(hook=hook, about=about, use=use, care=care, parts=(', '.join(ING[n] for n in names), ', '.join(names)))


TEXTS = {
    # ── Hair ──
    'Bohubrihi Hair Oil': _t(
        ('শ্যাম্পুর আগে আধা ঘণ্টা, শুধু চুলের জন্য।', 'Half an hour before shampoo, just for your hair.'),
        ('নারকেল আর কাঠবাদামের তেলে আমলকী, শিকাকাই, মেথি, জবা আর জাফরান। চুল পড়া, রুক্ষ চুল আর আগা ফাটার রুটিনে রাখতে পারেন।',
         'Coconut and almond oil with amla, shikakai, fenugreek, hibiscus and saffron. For hair fall, rough hair and split ends.'),
        ('বোতলটা ২ মিনিট গরম পানিতে রাখুন। হালকা গরম তেল স্ক্যাল্পে ৩-৫ মিনিট ম্যাসাজ করুন, অন্তত ৩০ মিনিট পর শ্যাম্পু করুন।',
         'Stand the bottle in hot water for 2 minutes. Massage the warm oil into your scalp for 3-5 minutes, then shampoo after at least 30.'),
        'Coconut oil, Almond oil, Amla, Shikakai, Fenugreek, Hibiscus, Saffron, Essential oils'),
    'Bohubrihi Shampoo': _t(
        ('রোজকার চুলের যত্ন শুরু হোক এখান থেকে।', 'Where everyday hair care begins.'),
        ('প্রতিদিনের শ্যাম্পু। চুল পড়া, রুক্ষ বা পাতলা চুলের রুটিনে রাখতে পারেন।',
         'An everyday shampoo for hair fall, rough hair and thin hair.'),
        (SHAMPOO[0] + ' পরে কন্ডিশনার দিন।', SHAMPOO[1] + ' Follow with conditioner.')),
    'Bohubrihi Conditioner': _t(
        ('শ্যাম্পুর পর চুলে জট? এই ধাপটা বাদ দেবেন না।', 'Tangles after shampoo? Do not skip this step.'),
        ('শ্যাম্পুর পর ব্যবহারের কন্ডিশনার। রুক্ষ চুল আর আগা ফাটার জন্য।', 'A conditioner for rough hair and split ends.'),
        ('শ্যাম্পুর পর ভেজা চুলের মাঝখান থেকে আগা পর্যন্ত লাগান, একটু রেখে ধুয়ে ফেলুন।',
         'After shampoo, smooth from mid-length to tips, leave for a moment, then rinse.')),
    'Hair Talc Pack': _t(
        ('তেল-শ্যাম্পুর বাইরে চুলের জন্য আলাদা একটা দিন।', 'A treat day for your hair, beyond oil and shampoo.'),
        ('চুলের গুঁড়া প্যাক। চুল পড়া, রুক্ষ চুল আর আগা ফাটার রুটিনে রাখতে পারেন।',
         'A powder pack for hair. For hair fall, rough hair and split ends.')),
    'Silk Hair Serum': _t(
        ('কয়েক ফোঁটাতেই সিল্কের মতো ছোঁয়া।', 'A silky touch in a few drops.'),
        ('রোজমেরি, জোজোবা আর ল্যাভেন্ডারের ঘন লিভ-ইন সিরাম। রুক্ষ, ফ্রিজি চুল, আগা ফাটা আর চুল পড়ার রুটিনে রাখতে পারেন। তেলতেলে বা চটচটে নয়, স্টাইল করাও সহজ।',
         'A rich leave-in serum with rosemary, jojoba and lavender. For rough or frizzy hair, split ends and a hair-fall routine. Not oily or sticky, and it makes styling easier.'),
        ('শ্যাম্পুর পর, ব্লো-ড্রাইয়ের আগে বা বাইরে যাওয়ার আগে ২-৩ ফোঁটা চুলের আগায় লাগান। স্ক্যাল্পে দিলে ২-৩ মিনিট ম্যাসাজ করুন। ধুতে হবে না। লম্বা বা ঘন চুলে একটু বেশি লাগবে।',
         'After shampoo, before a blow-dry or before going out, smooth 2-3 drops over the ends. On the scalp, massage for 2-3 minutes. No need to rinse. Long or thick hair needs a little more.'),
        'Rosemary, Jojoba oil, Aloe vera, Lavender oil, Vitamin E, Oregano oil',
        ('প্রথমবার হাতের কব্জিতে একটু লাগিয়ে দেখে নিন। খোলার পর ৬ মাসের মধ্যে শেষ করুন।', 'Try a little on your wrist first. Finish it within 6 months of opening.')),
    'Anti-Dandruff Oil': _t(
        ('কালো জামা পরতে দুবার ভাবতে হয়?', 'Think twice before wearing black?'),
        ('নিম, টি-ট্রি আর কালোজিরার তেল। খুশকি, শুষ্ক আর চুলকানো স্ক্যাল্পের যত্নে।',
         'Neem, tea tree and black seed oil, for a flaky, dry or itchy scalp.'),
        OIL, 'Neem oil, Tea tree oil, Coconut oil, Black seed oil, Aloe vera, Rosemary, Fenugreek, Vitamin E, Camphor'),
    'Anti-Dandruff Shampoo': _t(
        ('মাথায় ঠান্ডা, ঝরঝরে একটা অনুভূতি।', 'A cool, fresh feeling on your scalp.'),
        ('টি-ট্রি, নিম আর মেনথলের শ্যাম্পু। খুশকি, চুলকানি আর তৈলাক্ত স্ক্যাল্পের জন্য।',
         'Tea tree, neem and menthol shampoo, for dandruff, itchiness and an oily scalp.'),
        SHAMPOO, 'Tea tree, Neem, Aloe vera, Rosemary, Vitamin E, Lemon, Menthol, Glycerin'),
    'Frizz Fighter': _t(
        ('বৃষ্টির দিনেও চুল থাকুক কথামতো।', 'For hair that listens, even on a rainy day.'),
        ('উড়ো উড়ো, ফ্রিজি আর রুক্ষ চুল নরম আর সামলানো সহজ রাখার জন্য।', 'For flyaway, frizzy and rough hair that needs taming.'),
        ('হালকা ভেজা চুলে মাঝখান থেকে আগা পর্যন্ত লাগান। চাইলে ওপরে Silk Hair Serum দিন।',
         'Smooth through damp hair from mid-length to tips. Add Silk Hair Serum on top if you like.'),
        'Argan oil, Aloe vera, Coconut oil, Vitamin E, Keratin protein, Shea butter, Glycerin, Jojoba oil'),
    'Hair Emergency Gel': _t(
        ('চুলের অবস্থা খারাপ? আধা ঘণ্টা সময় দিন।', 'Bad hair month? Give it half an hour.'),
        ('৩০টি ফার্মেন্টেড ভেষজ আর দেশি বীজের জেল। শ্যাম্পুর আগে রুক্ষ, শুষ্ক চুলের কন্ডিশনিং।',
         'A gel of 30 fermented herbs and Bangladeshi seeds. Conditioning before shampoo, for rough, dry hair.'),
        ('আগে চুলে তেল দিন। তারপর জেলটা মাঝখান থেকে আগা পর্যন্ত লাগিয়ে ৩০ মিনিট রাখুন, শেষে শ্যাম্পু করে ফেলুন। আলাদা কন্ডিশনার লাগবে না।',
         'Oil your hair first. Smooth the gel from mid-length to tips, leave for 30 minutes, then shampoo. No conditioner needed.'),
        '30 fermented herbal extracts, Flaxseed, Fenugreek, Black seed, Vitamin E'),
    'Hair Mist': _t(
        ('বেরোনোর আগে চুলে এক ঝলক মিষ্টি গন্ধ।', 'One sweet-smelling spritz before you go.'),
        ('গোলাপজল আর ল্যাভেন্ডারের হালকা স্প্রে। চটচটে নয়, সব ধরনের চুলে চলে।',
         'A light rose water and lavender spray. Not sticky, and fine for every hair type.'),
        ('চুলে হালকা করে স্প্রে করুন, যখন ইচ্ছে।', 'Spray lightly over your hair whenever you like.'),
        'Rose water, Aloe vera, Argan oil, Vitamin E, Glycerin, Keratin protein, Lavender oil, Botanical extracts, Fragrance'),
    'Hair Spa Mask': _t(
        ('পার্লারে না গিয়েই চুলের স্পা।', 'A hair spa without leaving home.'),
        ('রুক্ষ চুল আর আগা ফাটার জন্য হেয়ার মাস্ক। চুলে আর স্ক্যাল্পে, দুই জায়গায়ই চলে।',
         'A mask for rough hair and split ends. Use it on hair and scalp.'),
        ('শ্যাম্পুর পর হালকা ভেজা চুলে ১০-১৫ মিনিট রেখে ধুয়ে ফেলুন। সপ্তাহে ১-২ বার।',
         'After shampoo, leave on damp hair for 10-15 minutes, then rinse. Once or twice a week.')),
    'Saffron Hair Oil': _t(
        ('চুলের জন্য একটু রাজকীয় আয়োজন।', 'A little royal treatment for your hair.'),
        ('জাফরানের সাথে পাঁচ রকম তেল, মেথি আর আমলকী। শুষ্ক, রুক্ষ আর দুর্বল চুলের জন্য।',
         'Saffron with five oils, fenugreek and amla. For dry, rough and weak hair.'),
        OIL, 'Saffron, Coconut oil, Castor oil, Almond oil, Olive oil, Black seed oil, Vitamin E, Fenugreek, Amla'),
    'Saffron Shampoo': _t(
        ('পরিষ্কার চুল, নরম ছোঁয়া।', 'Clean hair with a soft touch.'),
        ('জাফরান, আরগান অয়েল আর কেরাটিনের কোমল শ্যাম্পু। শুষ্ক আর রুক্ষ চুলের জন্য।',
         'A gentle shampoo with saffron, argan oil and keratin. For dry and rough hair.'),
        SHAMPOO, 'Saffron, Aloe vera, Coconut extract, Argan oil, Vitamin E, Keratin protein, Glycerin, Botanical extracts'),

    # ── Face ──
    'Bliss Gel': _t(
        ('ঘরে একটা জেল রাখলে এটাই রাখুন।', 'If you keep one gel at home, keep this one.'),
        ('অ্যালোভেরা আর শসার ঠান্ডা, হালকা জেল। রোদ থেকে ফিরে, মেকআপের আগে বা স্ক্যাল্পে, সব জায়গায় চলে।',
         'A cool, light aloe and cucumber gel. After the sun, under make-up or on your scalp, it does it all.'),
        ('পরিষ্কার ত্বকে পাতলা করে লাগান।', 'Smooth a thin layer over clean skin.'),
        'Aloe vera, Cucumber, Vitamin E, Rose water, Green tea, Glycerin, Tea tree, Neem'),
    'Butter Glow Face Wash': _t(
        ('মুখ ধোয়ার পর টানটান লাগে? এটা ধরে দেখুন।', 'Face feels tight after washing? Try this one.'),
        ('ক্রিমের মতো নরম ফেসওয়াশ। শুষ্ক আর সংবেদনশীল ত্বকের জন্য, সকালে আর রাতে।',
         'A creamy, soft face wash for dry and sensitive skin, morning and night.'),
        ('ভেজা মুখে ১-২ মিনিট আলতো করে ম্যাসাজ করুন, তারপর ঠান্ডা পানি দিয়ে ধুয়ে ফেলুন।',
         'Massage over a wet face for 1-2 minutes, then rinse with cool water.')),
    'Oil Control Face Wash': _t(
        ('দুপুর হতেই মুখ তেলতেলে?', 'Shiny by noon?'),
        ('টি-ট্রি, নিম আর গ্রিন টির ফেসওয়াশ। তৈলাক্ত আর ব্রণপ্রবণ ত্বকের জন্য।',
         'Tea tree, neem and green tea face wash, for oily and acne-prone skin.'),
        WASH, 'Tea tree, Neem, Aloe vera, Green tea, Lemon, Vitamin E, Salicylic blend, Glycerin'),
    'Mango Face Wash': _t(
        ('আমের দিনের মতো ফুরফুরে সকাল।', 'A morning as cheerful as mango season.'),
        ('স্বাভাবিক ত্বকের ম্যাংগো ফেসওয়াশ। শুষ্ক ত্বকেও ব্যবহার করতে পারেন।', 'A mango face wash for normal skin. Fine for dry skin too.'), WASH),
    'Saffron Face Wash': _t(
        ('দিন শুরু হোক জাফরান দিয়ে।', 'Start the day with saffron.'),
        ('জাফরান রেঞ্জের প্রিমিয়াম ফেসওয়াশ। উজ্জ্বলতার রুটিনে রাখতে পারেন।', 'The premium face wash of our saffron range, for a glow routine.'), WASH),
    'Brightening Serum': _t(
        ('প্রতিদিন কয়েক ফোঁটা, ত্বকে সতেজ ভাব।', 'A few drops a day for a fresh look.'),
        ('ভিটামিন সি-র হালকা সিরাম। নিষ্প্রাণ আর অসমান রঙের ত্বকের রুটিনে রাখতে পারেন। মুখে, ঘাড়ে আর হাতে চলে, চটচটে নয়।',
         'A light vitamin C serum for dull, uneven-looking skin. Use it on your face, neck and hands. Not sticky.'),
        ('মুখ ধুয়ে ২-৩ ফোঁটা আলতো করে লাগান, তারপর ময়েশ্চারাইজার। দিনে বাইরে গেলে সানস্ক্রিন দিন।',
         'On a clean face, smooth in 2-3 drops, then moisturiser. Add sunscreen if you go out in the day.'),
        'Vitamin C',
        ('প্রথমবার হাতের কব্জিতে একটু লাগিয়ে দেখে নিন।', 'Try a little on your wrist first.')),
    'Cheek Serum': _t(
        ('লাগালেন, মিশে গেল, চটচট নেই।', 'On, absorbed, and not sticky.'),
        ('টি-ট্রি অয়েল আর শসার নির্যাসের হালকা ফেস সিরাম। সংবেদনশীল, তৈলাক্ত বা ব্রণপ্রবণ ত্বকেও ব্যবহার করতে পারেন।',
         'A light face serum with tea tree oil and cucumber extract. Sensitive, oily and acne-prone skin can use it too.'),
        ('মুখ ধুয়ে মুছে নিন। ২-৩ ফোঁটা গালে আর পুরো মুখে আলতো চাপ দিয়ে লাগান, তারপর ময়েশ্চারাইজার। দিনে বাইরে গেলে সানস্ক্রিন দিন।',
         'Wash and pat dry. Press 2-3 drops over your cheeks and face, then moisturiser. Add sunscreen if you go out in the day.'),
        'Tea tree oil, Cucumber',
        ('প্রথমবার হাতের কব্জিতে একটু লাগিয়ে দেখে নিন। জ্বালা করলে ধুয়ে ফেলুন।', 'Try a little on your wrist first. If it stings, rinse it off.')),
    'Cream Face Pack': _t(
        ('গুলতে হবে না, খুলেই মুখে।', 'No mixing. Open and apply.'),
        ('ক্রিমের মতো নরম ফেস প্যাক। ব্রণপ্রবণ ত্বকে আর ব্রণের দাগে ব্যবহার করতে পারেন।', 'A creamy face pack for acne-prone skin and acne marks.'),
        ('মুখ পরিষ্কার করে প্যাক লাগান, তারপর ধুয়ে ফেলুন। ব্রণ থাকলে সপ্তাহে ৩ দিন।',
         'Apply to a clean face, then rinse off. If you have pimples, use it 3 days a week.')),
    'Brightening Boost': _t(
        ('রোদে পোড়া সপ্তাহের শেষে একটু আদর।', 'A little love after a week in the sun.'),
        ('কমলা, হলুদ, গোলাপ আর মুলতানি মাটির ভেষজ ফেস প্যাক। রোদে পোড়া আর নিষ্প্রাণ ত্বকের যত্নে।',
         'A herbal face pack with orange, turmeric, rose and multani mati, for tanned and dull skin.'),
        ASK, 'Orange, Almond, Aloe vera, Turmeric, Rose petal, Multani mati, Banana, Potato, Orange peel, Vitamin E',
        ('এটা গায়ের রং বদলায় না, ত্বকের যত্ন নেয়।', 'It cares for your skin. It does not change your skin colour.')),
    'De-Tan Pack': _t(
        ('রোদে ঘুরে এসেছেন? ১৫ মিনিট নিন।', 'Been out in the sun? Take 15 minutes.'),
        ('মুলতানি মাটি, চন্দন আর যষ্টিমধুর গুঁড়া প্যাক। রোদে পোড়া ত্বকের জন্য।',
         'A powder pack of multani mati, sandalwood and licorice for sun-tanned skin.'),
        ('মধু আর লেবুর রসে গুলে লাগান। ১৫ মিনিট পর শুকিয়ে গেলে ধুয়ে ফেলুন।',
         'Mix with honey and lemon juice, apply, and rinse off after 15 minutes once dry.'),
        'Multani mati, Orange peel, Sandalwood, Licorice, Aloe vera, Turmeric',
        ('লেবু মেশানো প্যাক মুখে নিয়ে রোদে যাবেন না।', 'Stay out of the sun while a lemon pack is on.')),
    'Charcoal Mask': _t(
        ('তেলতেলে মুখের জন্য ছোট্ট একটা বিরতি।', 'A short break for an oily face.'),
        ('তৈলাক্ত ত্বকের জন্য চারকোল মাস্ক।', 'A charcoal mask for oily skin.'),
        ('পরিষ্কার মুখে পাতলা করে লাগান, তারপর ধুয়ে ফেলুন।', 'Apply a thin layer to a clean face, then rinse off.'),
        care=('চোখের চারপাশে লাগাবেন না।', 'Keep away from your eyes.')),
    'Charcoal Scrub': _t(
        ('দিনের সব ধুলো আজই নামুক।', 'Let the day\'s dust go today.'),
        ('চারকোল দেওয়া স্ক্রাব। বড় লোমকূপের যত্নে ব্যবহার করতে পারেন।', 'A charcoal scrub you can use for open pores.'), SCRUB, '', NO_RUB),
    'Coffee Scrub': _t(
        ('কফির গন্ধে গোসল, আর কী চাই?', 'A shower that smells of coffee. What more?'),
        ('মিহি কফি আর নারকেল তেলের স্ক্রাব। কফি বিন এসেছে পার্বত্য চট্টগ্রাম থেকে।',
         'Fine coffee and coconut oil. The beans come from the Chittagong Hill Tracts.'),
        SCRUB, 'Coffee, Coconut oil', NO_RUB),
    'Neem Toner': _t(
        ('মুখ ধোয়ার পর নিমের সতেজ ছোঁয়া।', 'A fresh touch of neem after washing.'),
        ('নিমের টোনার। ব্রণপ্রবণ ত্বকে আর ব্রণের দাগে ব্যবহার করতে পারেন।', 'A neem toner for acne-prone skin and acne marks.'),
        ('তুলায় নিয়ে মুখে লাগান, তারপর ক্রিম দিন।', 'Wipe over your face with cotton, then follow with cream.')),
    'Pore Minimizing Toner': _t(
        ('গোলাপজল আর পুদিনায় মুখ ফ্রেশ।', 'Fresh as rose water and mint.'),
        ('বড় লোমকূপের যত্নে ব্যবহারের টোনার।', 'A toner for skin with open pores.'),
        ('রাতে মুখ ধোয়ার পর তুলায় নিয়ে মুখে বা ঘাড়ে লাগান, তারপর ক্রিম দিন। সকালে মুখ ধুয়ে ফেলুন।',
         'At night, wipe over a clean face or neck with cotton, then use a cream. Wash your face in the morning.'),
        'Rose water, Witch hazel, Mint, Menthol',
        ('পুদিনা আর মেনথলের জন্য একটু ঝাঁঝ লাগতে পারে।', 'Mint and menthol can tingle a little.')),
    'Sunscreen': _t(
        ('রোদে বেরোনোর আগে শেষ ধাপ।', 'The last step before you step out.'),
        ('দিনের বেলা মুখে ব্যবহারের সানস্ক্রিন। SPF 50।', 'A daytime sunscreen for your face. SPF 50.'),
        ('সকালে মুখ ধুয়ে ময়েশ্চারাইজার দিন, তার ওপর সানস্ক্রিন লাগান।', 'In the morning, wash, moisturise, then put sunscreen on top.'),
        'Multani mati, Zinc oxide, Rose extract, Vitamins, Glycerin, Lemon, Milk, Aloe vera'),
    'Sunshine BB Cream': _t(
        ('পাঁচ মিনিটে রেডি হওয়ার দিনের জন্য।', 'For days when you have five minutes to get ready.'),
        ('হালকা কভারেজের বিবি ক্রিম। একা চলে, মেকআপের বেস হিসেবেও চলে।', 'A BB cream with light coverage. Wear it alone or under make-up.'),
        ('পরিষ্কার মুখে অল্প নিয়ে আঙুল দিয়ে মিশিয়ে দিন।', 'Blend a little over a clean face with your fingers.'),
        'Aloe vera, Vitamin E, Niacinamide, Almond oil, Jojoba oil, Glycerin, Zinc oxide, Botanical extracts, Mineral pigments'),
    'Ultra Hydrating Day Cream': _t(
        ('দিনের শুরুটা হোক নরম ত্বকে।', 'A soft start to the day.'),
        ('হালকা ডে ক্রিম, তেলতেলে নয়। শুষ্ক ত্বকের জন্য।', 'A light day cream that is not greasy, for dry skin.'),
        ('সকালে পরিষ্কার মুখে লাগান।', 'Smooth over a clean face in the morning.'),
        'Glycerin, Vitamin E, Botanical extracts, SPF filter',
        ('এতে এসপিএফ ফিল্টার আছে, তবু রোদে গেলে ওপরে সানস্ক্রিন দিন।', 'It has an SPF filter, but still wear sunscreen on top in the sun.')),
    'Ultra Hydrating Night Cream': _t(
        ('আপনি ঘুমান, ত্বক পাক আরাম।', 'You sleep. Let your skin rest too.'),
        ('শিয়া বাটার আর হায়ালুরোনিক অ্যাসিডের ঘন নাইট ক্রিম। শুষ্ক আর রুক্ষ ত্বকের জন্য।',
         'A rich night cream with shea butter and hyaluronic acid, for dry and rough skin.'),
        NIGHT, 'Aloe vera, Hyaluronic acid, Shea butter, Almond oil, Vitamin E, Glycerin, Jojoba oil, Rose extract, Niacinamide'),
    'Bliss Cream': _t(
        ('শুষ্ক ত্বকের সকালের বন্ধু।', 'A morning friend for dry skin.'),
        ('শুষ্ক ত্বকের ময়েশ্চারাইজার ক্রিম।', 'A moisturising cream for dry skin.'),
        ('সকালে পরিষ্কার মুখে লাগান, তার ওপর সানস্ক্রিন দিন।', 'Apply to a clean face in the morning, then sunscreen on top.')),
    'Shimmering Cream': _t(
        ('মেকআপের আগে, বা এমনিতেই।', 'Before make-up, or just because.'),
        ('দুধ, দই, কমলা আর চন্দনের ক্রিম। শুষ্ক, নিষ্প্রাণ ত্বকের যত্নে।', 'A cream with milk, yogurt, orange and sandalwood, for dry, dull skin.'),
        FACE, 'Milk, Aloe vera, Orange, Yogurt, Sandalwood, Potato, Vitamin E, Glycerin, Essential oils',
        ('এটা রাতারাতি গায়ের রং বদলায় না।', 'It does not change your skin colour overnight.')),
    'Glow Silk Cream': _t(
        ('হালকা ক্রিম, মিষ্টি গন্ধ।', 'A light cream with a lovely scent.'),
        ('দুধের প্রোটিন আর সূর্যমুখীর তেলের ময়েশ্চারাইজিং ক্রিম। শুষ্ক, স্বাভাবিক আর মিশ্র ত্বকের জন্য।',
         'A moisturising cream with milk protein and sunflower oil, for dry, normal and combination skin.'),
        FACE, 'Beeswax, Mineral oil, Glycerin, Lanolin oil, Sunflower seed oil, Milk protein, Charcoal, Fragrance'),
    'Mesta Out Cream': _t(
        ('মেছতার যত্নে ধৈর্যই আসল।', 'With melasma, patience is everything.'),
        ('মেছতা, দাগ আর রোদে নিষ্প্রাণ হয়ে যাওয়া ত্বকের যত্নে ভেষজ ক্রিম।', 'A herbal cream for skin with melasma, dark spots or sun dullness.'),
        (FACE[0] + ' দিনে বাইরে গেলে সানস্ক্রিন দিন।', FACE[1] + ' Wear sunscreen when you go out.'), '',
        ('এটা গায়ের রং বদলায় না।', 'It does not change your skin colour.')),
    'Mite Cream': _t(
        ('ব্রণ গেছে, দাগ রয়ে গেছে?', 'Pimples gone, marks still there?'),
        ('ব্রণ শুকিয়ে যাওয়ার পর দাগের জায়গায় ব্যবহারের নাইট ক্রিম।', 'A night cream for the marks left after pimples have dried.'),
        ('প্রতিদিন রাতে ঘুমানোর আগে পরিষ্কার মুখে লাগান।', 'Every night before bed, on a clean face.'), '',
        ('ব্রণ বা বাম্পস থাকা অবস্থায় ব্যবহার করবেন না।', 'Do not use it while you still have pimples or bumps.')),
    'Saffron Cream': _t(
        ('ঘুমের আগে দুই মিনিটের বিলাসিতা।', 'Two minutes of luxury before bed.'),
        ('জাফরান আর হলুদের নাইট ক্রিম। শুষ্ক, ক্লান্ত ত্বকের জন্য।', 'A saffron and turmeric night cream for dry, tired skin.'),
        NIGHT, 'Saffron, Turmeric, Essential oils'),
    'Saffron Gel': _t(
        ('জাফরানের যত্ন, জেলের মতো হালকা।', 'Saffron care, light as a gel.'),
        ('তেলতেলে নয়, তাড়াতাড়ি মিশে যায়। ক্রিম ভারী লাগলে এটা নিন।', 'Not greasy and quick to absorb. Choose it if creams feel heavy.'),
        FACE, 'Saffron, Botanical extracts'),
    'Radiance Nectar': _t(
        ('বয়স তো সংখ্যা, যত্নটাই আসল।', 'Age is a number. Care is what counts.'),
        ('প্রিমিয়াম অ্যান্টি-রিংকেল ক্রিম। বয়সের ছাপের যত্নে ব্যবহার করতে পারেন।', 'A premium anti-wrinkle cream for skin with fine lines.'), FACE),
    'Collagen Gel': _t(
        ('ভারী ক্রিম ভালো লাগে না? জেল নিন।', 'Not a fan of heavy cream? Take the gel.'),
        ('বয়সের ছাপের যত্নে ব্যবহারের হালকা জেল।', 'A light gel for skin with fine lines.'), FACE),
    'Vitamin Glow Shot': _t(
        ('সামনে বিয়ে বা দাওয়াত?', 'A wedding or party coming up?'),
        ('নিষ্প্রাণ, ক্লান্ত ত্বকের যত্নে, আর অনুষ্ঠানের আগের রুটিনে রাখার মতো।', 'For dull, tired skin, and for your routine before a big day.')),
    'Eye Gel': _t(
        ('রাত জাগা চোখের জন্য ঠান্ডা আরাম।', 'Cool comfort for late-night eyes.'),
        ('শসা, আলু আর গ্রিন টির হালকা জেল। চোখের নিচের নরম ত্বকের যত্নে।',
         'A light gel with cucumber, potato and green tea for the soft skin under your eyes.'),
        ('পরিষ্কার ত্বকে চোখের নিচে একটু নিয়ে আঙুলের ডগা দিয়ে আলতো করে চেপে লাগান।', 'Dab a little under your eyes with a fingertip, on clean skin.'),
        'Aloe vera, Cucumber, Potato, Rose water, Vitamin E, Green tea, Hyaluronic acid, Glycerin',
        ('চোখের ভেতরে যেন না যায়।', 'Do not get it in your eyes.')),
    'Lip Scrub': _t(
        ('লিপস্টিক ভেঙে ভেঙে যায়? আগে স্ক্রাব।', 'Lipstick looking patchy? Scrub first.'),
        ('চিনি আর মধুর লিপ স্ক্রাব। শুষ্ক ঠোঁটের মরা চামড়া তোলার জন্য।', 'A sugar and honey scrub to lift dead skin from dry lips.'),
        ('ভেজা ঠোঁটে আলতো করে ঘষে ধুয়ে ফেলুন, তারপর Lip Soother দিন।', 'Rub gently over damp lips, rinse, then follow with Lip Soother.'),
        'Sugar, Honey, Beetroot, Almond oil, Coconut oil, Vitamin E, Shea butter, Papaya',
        ('ঠোঁট ফেটে রক্ত বের হলে স্ক্রাব করবেন না।', 'Do not scrub lips that are cracked and bleeding.')),
    'Lip Soother': _t(
        ('দিনের শেষ কাজ, ঠোঁটের একটু যত্ন।', 'Last thing at night, a little care for your lips.'),
        ('বিটরুট, মধু আর শিয়া বাটারের লিপ কেয়ার। শুষ্ক, ফাটা আর রুক্ষ ঠোঁটের জন্য।',
         'Lip care with beetroot, honey and shea butter, for dry, chapped and rough lips.'),
        ('ঘুমানোর আগে ঠোঁটে লাগান। লিপস্টিকের আগেও দিতে পারেন।', 'Put it on before bed, or under lipstick.'),
        'Beetroot, Vitamin E, Almond oil, Papaya, Honey, Carrot, Shea butter, Coconut oil'),

    # ── Body ──
    'Luminous Scrub': _t(
        ('সপ্তাহের ক্লান্তি ধুয়ে ফেলার স্ক্রাব।', 'Scrub the week away.'),
        ('দুধ আর এপ্রিকটের স্ক্রাব। রুক্ষ আর নিষ্প্রাণ ত্বকের জন্য।', 'A milk and apricot scrub for rough, dull skin.'),
        SCRUB, 'Milk, Apricot', NO_RUB),
    'Silk Lotion': _t(
        ('গোসলের পর সিল্কের মতো একটা ছোঁয়া।', 'A touch of silk after your shower.'),
        ('শিয়া আর কোকো বাটারের হালকা বডি লোশন। তেলতেলে নয়, শুষ্ক আর রুক্ষ ত্বকের জন্য।',
         'A light body lotion with shea and cocoa butter. Not greasy, made for dry and rough skin.'),
        ('গোসলের পর সারা শরীরে লাগান।', 'Smooth all over after a shower.'),
        'Aloe vera, Shea butter, Coconut oil, Almond oil, Glycerin, Vitamin E, Cocoa butter, Jojoba oil, Rose extract'),
    'Saffron Body Wash': _t(
        ('রোজকার গোসলে একটু জাফরান।', 'A little saffron in your daily shower.'),
        ('জাফরান, হলুদ আর শিয়া বাটারের বডি ওয়াশ, সাথে মিষ্টি গন্ধ।', 'A sweet-smelling body wash with saffron, turmeric and shea butter.'),
        ('ভেজা ত্বকে বা লুফায় নিয়ে ফেনা করুন, তারপর ধুয়ে ফেলুন। রোজ চলবে।', 'Lather on wet skin or a loofah, then rinse. Fine for every day.'),
        'Saffron, Coconut oil, Turmeric, Glycerin, Shea butter, Neem, Orange peel oil, Vitamin E, Rose oil, Oatmeal'),
    'Hand Cream': _t(
        ('বাসন মাজা, কাপড় ধোয়া হাতেরও আদর লাগে।', 'Hands that do everything deserve some love.'),
        ('শিয়া আর কোকো বাটারের হ্যান্ড ক্রিম। চটচটে নয়, রুক্ষ আর শুষ্ক হাতের জন্য।',
         'A hand cream with shea and cocoa butter. Not sticky, made for rough, dry hands.'),
        ('হাত ধোয়ার পর অল্প নিয়ে মেখে নিন, যতবার দরকার।', 'Rub in a little after washing your hands, as often as you like.'),
        'Aloe vera, Shea butter, Almond oil, Coconut oil, Vitamin E, Glycerin, Cocoa butter, Jojoba oil, Rose extract'),
    'Foot Cream': _t(
        ('সারাদিন যে পা আপনাকে বয়ে বেড়ায়, তার জন্য।', 'For the feet that carry you all day.'),
        ('পা ফাটা আর রুক্ষ পায়ের জন্য ক্রিম।', 'A cream for cracked heels and rough feet.'),
        ('পা ধুয়ে শুকিয়ে গোড়ালি আর রুক্ষ জায়গায় লাগান। রাতে ঘুমানোর আগে লাগালে সুবিধা।',
         'Wash and dry your feet, then work into heels and rough spots. Bedtime is the easiest time.')),
    'Foot Revive': _t(
        ('শীত এলেই পা ফাটে? রাতের রুটিনে রাখুন।', 'Heels crack every winter? Make this a nightly habit.'),
        ('পানির মতো পাতলা ফুট কেয়ার। রুক্ষ পা আর পা ফাটার জন্য।', 'A foot treatment as light as water, for rough feet and cracked heels.'),
        ('প্রতিদিন রাতে পরিষ্কার পায়ে লাগান।', 'Apply to clean feet every night.'),
        'Apple cider vinegar, Olive oil, Coconut oil, Essential oils, Rock salt', ('কাটা জায়গায় লাগাবেন না।', 'Do not use on cuts.')),

    # ── Soaps ──
    'Aloevera Bar': _t(
        ('গরমের দিনে আরামের একটা গোসল।', 'A soothing wash on a hot day.'),
        ('অ্যালোভেরা আর শিয়া বাটারের কোমল সাবান। শুষ্ক আর সংবেদনশীল ত্বকের জন্য, রোজকার।',
         'A gentle everyday soap with aloe and shea butter, for dry and sensitive skin.'),
        SOAP, 'Aloe vera, Coconut oil, Olive oil, Glycerin, Shea butter, Vitamin E, Honey, Essential oils'),
    'Charcoal Bar': _t(
        ('ঘাম, ধুলো, তেল, সব ধুয়ে যাক।', 'Sweat, dust and oil, down the drain.'),
        ('চারকোল, নিম আর টি-ট্রির সাবান। তৈলাক্ত আর ব্রণপ্রবণ ত্বকের জন্য।', 'Charcoal, neem and tea tree soap for oily and acne-prone skin.'),
        SOAP, 'Activated charcoal, Aloe vera, Tea tree, Coconut oil, Olive oil, Glycerin, Vitamin E, Neem, Essential oils'),
    'Collagen Bar': _t(
        ('সাবানেও একটু বিশেষ যত্ন।', 'Something special, even in a soap.'),
        ('প্রিমিয়াম কোলাজেন সাবান। বয়সের ছাপের যত্নে আর শরীরের ব্রণে ব্যবহার করতে পারেন।',
         'A premium collagen soap for skin with fine lines, and for body acne.'), SOAP),
    'Double Cleansing Bar': _t(
        ('মেকআপ, সানস্ক্রিন, ধুলো, এক সাবানেই।', 'Make-up, sunscreen and dust, one bar.'),
        ('চারকোল আর কেওলিন ক্লের সাবান। দিনশেষে মুখ আর লোমকূপ ভালো করে পরিষ্কার করতে।',
         'Charcoal and kaolin clay soap for a thorough clean at the end of the day.'),
        SOAP, 'Coconut oil, Olive oil, Castor oil, Glycerin, Activated charcoal, Kaolin clay, Tea tree, Aloe vera, Vitamin E, Shea butter, Essential oils'),
    'Hydrava Soap': _t(
        ('সাবান মেখে ত্বক শুকনো লাগবে কেন?', 'Why should soap leave you feeling dry?'),
        ('দুধ আর ভার্জিন নারকেল তেলের ময়েশ্চারাইজিং সাবান। শুষ্ক ত্বকের জন্য।', 'A moisturising soap with milk and virgin coconut oil, for dry skin.'),
        SOAP, 'Milk, Virgin coconut oil'),
    'Kojic Special Bar': _t(
        ('দাগ আর রোদে পোড়া নিয়ে ভাবছেন?', 'Dark spots and tan on your mind?'),
        ('কোজিক অ্যাসিড, ভিটামিন সি আর নায়াসিনামাইডের সাবান। মেছতা আর দাগের রুটিনে, মুখে আর শরীরে।',
         'Kojic acid, vitamin C and niacinamide soap for a melasma and dark-spot routine, on face and body.'),
        SOAP, 'Kojic acid, Glutathione, Vitamin C, Niacinamide, Licorice, Glycerin, Coconut oil, Aloe vera, Vitamin E'),
    'Neem Bar': _t(
        ('নানির ভরসার নিম, এখন সাবানে।', 'Grandma\'s trusted neem, now in a soap.'),
        ('নিমের সাবান। ব্রণপ্রবণ আর তৈলাক্ত ত্বকে, পিঠের ব্রণেও ব্যবহার করতে পারেন।',
         'A neem soap for oily and acne-prone skin, and for body acne.'), SOAP, 'Neem, Glycerin, Essential oils'),
    'Papaya Soap': _t(
        ('পাকা পেঁপের যত্ন, রোজকার সাবানে।', 'Ripe papaya in your everyday soap.'),
        ('পেঁপে আর মধুর সাবান। মরা চামড়া তুলে ত্বক পরিষ্কার রাখার জন্য।', 'Papaya and honey soap to lift dead skin and keep you clean.'),
        SOAP, 'Papaya, Coconut oil, Olive oil, Glycerin, Aloe vera, Vitamin E, Shea butter, Honey, Essential oils'),
    'Pimple Care Bar': _t(
        ('পিঠে ব্রণ? এই সাবানটা আপনার।', 'Pimples on your back? This is your bar.'),
        ('ব্রণপ্রবণ ত্বক আর পিঠের ব্রণের জন্য সাবান।', 'A soap for acne-prone skin and body acne.'), SOAP),
    'Saffron Goat Milk Soap': _t(
        ('দুধ আর জাফরানের গোসল, রানির মতো।', 'Milk and saffron. Bathe like a queen.'),
        ('ছাগলের দুধ, জাফরান আর মধুর প্রিমিয়াম সাবান। রোজ ব্যবহার করতে পারেন।', 'A premium soap of goat milk, saffron and honey, for every day.'),
        SOAP, 'Saffron, Goat milk, Coconut oil, Olive oil, Glycerin, Shea butter, Vitamin E, Honey, Aloe vera, Rose oil'),
    'Smoothing Bar': _t(
        ('রুক্ষ কনুই আর হাঁটুর কথা ভেবে।', 'With rough elbows and knees in mind.'),
        ('দুধ, মধু আর শিয়া বাটারের সাবান। শুষ্ক আর রুক্ষ ত্বকের জন্য।', 'Milk, honey and shea butter soap for dry, rough skin.'),
        SOAP, 'Aloe vera, Shea butter, Coconut oil, Olive oil, Glycerin, Vitamin E, Honey, Milk, Essential oils'),
    'Ubtan Bar': _t(
        ('গায়ে হলুদের উবটান, এখন রোজ।', 'The wedding ubtan, now every day.'),
        ('হলুদ, চন্দন, বেসন আর গোলাপের সাবান। রোদে পোড়া আর নিষ্প্রাণ ত্বকের যত্নে।',
         'Turmeric, sandalwood, gram flour and rose soap, for tanned and dull skin.'),
        SOAP, 'Turmeric, Sandalwood, Gram flour, Rose petal, Aloe vera, Multani mati, Milk, Vitamin E, Coconut oil'),
}

LANGS = ('bn', 'en')
_USE, _CARE = ('যেভাবে ব্যবহার করবেন', 'How to use'), ('খেয়াল রাখুন:', 'Good to know:')


def description(name, lang='bn'):
    t, i = TEXTS[name], LANGS.index(lang)
    html = f'<p class="lead">{t["hook"][i]}</p><p>{t["about"][i]}</p><h3>{_USE[i]}</h3><p>{t["use"][i]}</p>'
    if t['care']:
        html += f'<p><strong>{_CARE[i]}</strong> {t["care"][i]}</p>'
    return html


def ingredients(name, lang='bn'):
    return TEXTS[name]['parts'][LANGS.index(lang)]


def in_english(name, stored, kind):
    """The English for a stored text that is still ours, else the stored text. kind: description or ingredients."""
    return kind(name, 'en') if name in TEXTS and (stored or '').strip() == kind(name) else stored


def fingerprint(html):
    """Same for the same words, whatever the tags and spacing."""
    return hashlib.sha256(re.sub(r'<[^>]+>|&nbsp;|\s', '', html or '').encode()).hexdigest()[:12]


# The descriptions these replace. A text that is not in this list was changed in the admin, and is kept.
OLD_TEXTS = set('''
059117fd4d08 072e0107ae50 143786b5cb19 15f47c6348cc 197e0ca85199 1d5ffd53d0bb 1d80c16d2778 2c9504a73121
2da1513aa565 2fe15351918a 31128b1caf63 351e27b81cc8 357d4b961c19 35b28622f741 390156aa4295 3f16c8f993c4
3f8e2c6c7634 41ffc314815c 4d096fbfd86c 4eaac954dbbf 5029e4015c3c 51998dd7ebf5 51c57f21524f 54e3220e5bfe
5ad02cafa805 5d0d1b01d6b7 5e5bce376129 5f363086bf9d 629e65446fc4 6753e7d1f635 79b9f9228805 7e942c897ca3
7f4098ff7cc6 8463866ddc8a 8dafe79aa341 907a8d9a360a a3690dae6dbd a515cd737a13 aa98bfcb426e ac02594596e6
ac8aad40fa27 ad8439202bc8 adaa13be1f0b adb6c18b6271 b2fe0dfc9473 bb1bd2ed62be bca312c834af bd2c9592b6a7
beef2f2a1a83 bfff1f526478 d256b05cdadd d6f7686696ea e38dc5158cbc e4c292f419db e85e948ef882 e970369956cd
e989110a6338 ec23c2a015b0 ed49deacfc3c f12f4c43d321 f38f09d4cb08 f60c5073d1d0 fdc1e413c383
f15b7c74c40a c31cc3acbc36 5aa1ec9cc57e
'''.split())
