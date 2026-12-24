"""The shop's own guides for the blog, in Bangla and English.

Written around what people in Bangladesh type into Google. The Bangla goes into the database once
(sync_catalog.add_posts); after that the admin's Blog page decides. A visitor reading in English sees
the English from here for as long as the stored text is still this Bangla.
House rule: practical care, no promised results, and when to see a doctor.
"""
from product_text import fingerprint


def _p(slug, concerns, picture, title, body):
    return dict(slug=slug, concerns=concerns, picture=picture, title=title, body=body)


POSTS = [
    _p('hair-fall-which-oil-and-how', ['hair-fall'], 'hair-oil',
       ('চুল পড়া: কোন তেল নেবেন, কীভাবে লাগাবেন', 'Hair fall: which oil to choose and how to use it'),
       ('''<p>দিনে ৫০ থেকে ১০০টা চুল পড়া স্বাভাবিক। চিরুনি, বালিশ আর গোসলের পানিতে তার চেয়ে অনেক বেশি দেখলে যত্ন আর কারণ, দুটোর দিকেই নজর দিন।</p>
<h2>চুল পড়ার সাধারণ কারণ</h2><ul><li>কম ঘুম, মানসিক চাপ বা বড় অসুখের পর</li><li>আয়রন বা প্রোটিনের ঘাটতি, হঠাৎ ওজন কমানো</li><li>সন্তান জন্মের পরের কয়েক মাস</li><li>টেনে বাঁধা চুল, বেশি হিট আর কড়া কেমিক্যাল</li><li>বংশগত বা হরমোনের কারণ</li></ul>
<h2>কোন তেল নেবেন</h2><p>নারকেল আর কাঠবাদামের তেল চুলকে নরম রাখে, আঁচড়ানোর সময় ভাঙাও কমে। মেথি, আমলকী, শিকাকাই আর জবা আমাদের দেশের পুরোনো চুলের যত্নের অংশ। তেল চুল ভাঙা কমাতে সাহায্য করে, কিন্তু শরীরের ভেতরের কারণ তেল দিয়ে সারে না।</p>
<h2>তেল লাগানোর নিয়ম</h2><ol><li>বোতল ২ মিনিট গরম পানিতে রেখে তেল কুসুম গরম করুন।</li><li>আঙুলের ডগা দিয়ে স্ক্যাল্পে ৩-৫ মিনিট আলতো ম্যাসাজ করুন, নখ দিয়ে নয়।</li><li>অন্তত ৩০ মিনিট রেখে শ্যাম্পু করুন।</li><li>শ্যাম্পুর পর মাঝখান থেকে আগা পর্যন্ত কন্ডিশনার দিন।</li></ol><p>সপ্তাহে ১-২ দিন দিয়ে শুরু করুন। ভেজা চুল জোরে আঁচড়াবেন না।</p>
<h2>কখন ডাক্তার দেখাবেন</h2><p>হঠাৎ অনেক চুল পড়লে, গোল গোল জায়গা ফাঁকা হলে, স্ক্যাল্পে ঘা বা ব্যথা থাকলে, অথবা তিন মাসেও না কমলে ত্বকের ডাক্তার দেখান।</p>''',
        '''<p>Losing 50 to 100 hairs a day is normal. If your comb, pillow and shower show far more than that, look at both your care and the cause.</p>
<h2>Common causes of hair fall</h2><ul><li>Too little sleep, stress, or the months after a serious illness</li><li>Low iron or protein, or losing weight quickly</li><li>The first months after having a baby</li><li>Tight hairstyles, a lot of heat and harsh chemicals</li><li>Family history or hormones</li></ul>
<h2>Which oil to choose</h2><p>Coconut and almond oil keep hair soft, so less of it breaks when you comb. Fenugreek, amla, shikakai and hibiscus have long been part of hair care in Bangladesh. Oil helps with breakage. It does not treat a cause inside the body.</p>
<h2>How to oil your hair</h2><ol><li>Stand the bottle in hot water for 2 minutes to warm the oil.</li><li>Massage your scalp gently for 3-5 minutes with your fingertips, not your nails.</li><li>Leave it for at least 30 minutes, then shampoo.</li><li>Follow with conditioner from mid-length to tips.</li></ol><p>Start with once or twice a week, and go easy when combing wet hair.</p>
<h2>When to see a doctor</h2><p>See a skin doctor if a lot of hair falls suddenly, if you notice round bare patches, if your scalp is sore, or if it has not slowed in three months.</p>''')),

    _p('dandruff-shampoo-how-to-use', ['dandruff'], 'anti-dandruff-shampoo',
       ('খুশকি দূর করার উপায়: শ্যাম্পু ব্যবহারের সঠিক নিয়ম', 'Dandruff care: how to use an anti-dandruff shampoo properly'),
       ('''<p>খুশকির শ্যাম্পু কিনেও অনেকে ফল পান না, কারণ ফেনা করেই ধুয়ে ফেলেন। শ্যাম্পুকে স্ক্যাল্পে একটু সময় দিতে হয়।</p>
<h2>খুশকি, নাকি শুষ্ক স্ক্যাল্প?</h2><p>খুশকির আঁশ সাধারণত একটু তেলতেলে, সাদা বা হলদে, স্ক্যাল্পও তেলতেলে থাকে। শুষ্ক স্ক্যাল্পের আঁশ ছোট আর শুকনো, শীতে বাড়ে।</p>
<h2>শ্যাম্পু করার নিয়ম</h2><ol><li>চুল ভালো করে ভিজিয়ে শ্যাম্পু চুলে নয়, স্ক্যাল্পে লাগান।</li><li>আঙুলের ডগা দিয়ে আলতো করে ম্যাসাজ করুন। নখ দিয়ে খুঁটবেন না।</li><li>ফেনা কয়েক মিনিট রেখে ভালো করে ধুয়ে ফেলুন।</li><li>সপ্তাহে ২-৩ দিন দিয়ে শুরু করুন, কমে এলে একদিন।</li></ol>
<h2>খুশকি থাকলে তেল দেবেন?</h2><p>দিলে শ্যাম্পুর আগে অল্প সময়ের জন্য দিন। তেল সারা রাত রেখে দিলে তেলতেলে খুশকি বাড়তে পারে।</p>
<h2>যা এড়িয়ে চলবেন</h2><ul><li>ভেজা চুল বেঁধে রাখা</li><li>অন্যের চিরুনি বা তোয়ালে ব্যবহার</li><li>বালিশের কভার অনেকদিন না ধোয়া</li></ul>
<h2>কখন ডাক্তার দেখাবেন</h2><p>স্ক্যাল্প লাল হলে, মোটা আঁশ বা ঘা হলে, ভ্রু বা কানের পাশে ছড়ালে, অথবা কয়েক সপ্তাহেও না কমলে ত্বকের ডাক্তার দেখান।</p>''',
        '''<p>Many people buy a dandruff shampoo and see little change because they rinse it off at once. The shampoo needs a little time on your scalp.</p>
<h2>Dandruff or a dry scalp?</h2><p>Dandruff flakes are usually a bit greasy, white or yellowish, on an oily scalp. Dry-scalp flakes are small and dry, and get worse in winter.</p>
<h2>How to shampoo</h2><ol><li>Wet your hair well and put the shampoo on your scalp, not on the lengths.</li><li>Massage gently with your fingertips. Do not scratch.</li><li>Leave the lather for a few minutes, then rinse well.</li><li>Start with 2-3 times a week, then once a week when it settles.</li></ol>
<h2>Can you oil your hair with dandruff?</h2><p>If you do, use it for a short while before shampoo. Oil left on overnight can make greasy dandruff worse.</p>
<h2>What to avoid</h2><ul><li>Tying up wet hair</li><li>Sharing combs or towels</li><li>Going too long without washing your pillowcase</li></ul>
<h2>When to see a doctor</h2><p>See a skin doctor if your scalp is red, thickly scaled or sore, if it spreads to your eyebrows or ears, or if it has not settled in a few weeks.</p>''')),

    _p('face-wash-for-oily-acne-prone-skin', ['acne', 'oily-skin'], 'oil-control-face-wash',
       ('ব্রণ ও তৈলাক্ত ত্বকের জন্য কোন ফেসওয়াশ ভালো?', 'Which face wash is good for oily, acne-prone skin?'),
       ('''<p>তৈলাক্ত ত্বকে সবচেয়ে সাধারণ ভুল হলো বারবার মুখ ধোয়া। ত্বক বেশি শুকিয়ে গেলে জ্বালা করে, ব্রণও বেশি চোখে পড়ে।</p>
<h2>ফেসওয়াশে কী দেখবেন</h2><ul><li>কোমল ফেনা, ধোয়ার পর মুখ টানটান লাগবে না</li><li>নিম, টি-ট্রি, গ্রিন টি বা স্যালিসাইলিক জাতীয় উপাদান</li><li>মোটা দানার স্ক্রাব নেই, কারণ ঘষলে ব্রণ আরও লাল হয়</li></ul>
<h2>প্রতিদিনের সহজ রুটিন</h2><ol><li>সকালে আর রাতে ফেসওয়াশ, বেশি ঘামলে আরেকবার।</li><li>তুলায় টোনার।</li><li>হালকা জেল বা ক্রিম। তৈলাক্ত ত্বকেও ময়েশ্চারাইজার লাগে।</li><li>দিনে সানস্ক্রিন, না হলে ব্রণের দাগ আরও গাঢ় হতে পারে।</li></ol>
<h2>ব্রণ থাকলে যা করবেন না</h2><ul><li>ব্রণ খোঁটা বা চাপ দেওয়া, এতে দাগ থেকে যায়</li><li>একসাথে অনেক নতুন প্রোডাক্ট শুরু করা</li><li>চুলের তেল কপালে লেগে থাকতে দেওয়া</li></ul><p>নতুন রুটিনকে ৬-৮ সপ্তাহ সময় দিন। ত্বক এক রাতে বদলায় না।</p>
<h2>কখন ডাক্তার দেখাবেন</h2><p>ব্রণ বড়, ব্যথাযুক্ত বা গর্ত হয়ে গেলে, অথবা হঠাৎ অনেক বেড়ে গেলে ত্বকের ডাক্তার দেখান।</p>''',
        '''<p>The most common mistake with oily skin is washing it again and again. Skin that gets too dry becomes sore, and pimples show more.</p>
<h2>What to look for in a face wash</h2><ul><li>A gentle lather that does not leave your face tight</li><li>Neem, tea tree, green tea or a salicylic ingredient</li><li>No coarse grains, because rubbing makes pimples redder</li></ul>
<h2>A simple daily routine</h2><ol><li>Face wash morning and night, and once more if you sweat a lot.</li><li>Toner on cotton.</li><li>A light gel or cream. Oily skin needs moisture too.</li><li>Sunscreen in the daytime, or acne marks can get darker.</li></ol>
<h2>What not to do</h2><ul><li>Pick or squeeze pimples, which leaves marks</li><li>Start many new products at once</li><li>Let hair oil sit on your forehead</li></ul><p>Give a new routine 6-8 weeks. Skin does not change overnight.</p>
<h2>When to see a doctor</h2><p>See a skin doctor if your pimples are large, painful or leaving pits, or if they suddenly get much worse.</p>''')),

    _p('hair-serum-how-to-use', ['frizzy-hair', 'rough-hair'], 'silk-hair-serum',
       ('হেয়ার সিরাম ব্যবহারের নিয়ম: চুল সিল্কি রাখতে কখন, কতটুকু', 'How to use hair serum for silky hair: when and how much'),
       ('''<p>হেয়ার সিরাম চুলের ওপর পাতলা একটা আস্তর দেয়। তাতে চুল চকচকে দেখায়, জট কমে, আর্দ্র দিনে কম ফোলে। এটা তেলের মতো শ্যাম্পুর আগে নয়, শ্যাম্পুর পরে দিতে হয়।</p>
<h2>কীভাবে লাগাবেন</h2><ol><li>শ্যাম্পু আর কন্ডিশনারের পর তোয়ালে দিয়ে চেপে পানি শুষে নিন, ঘষবেন না।</li><li>হাতে ২-৩ ফোঁটা নিন। লম্বা বা ঘন চুলে ৪-৫ ফোঁটা।</li><li>দুই হাতে ছড়িয়ে চুলের মাঝখান থেকে আগা পর্যন্ত লাগান।</li><li>মোটা দাঁতের চিরুনি দিয়ে আঁচড়ে নিন। ধুতে হবে না।</li></ol>
<h2>কখন লাগাবেন</h2><p>প্রতিবার শ্যাম্পুর পর। বাইরে বেরোনোর আগে শুকনো চুলের আগায় এক ফোঁটাও দিতে পারেন।</p>
<h2>সাধারণ ভুল</h2><ul><li>গোড়ায় বা স্ক্যাল্পে দেওয়া, এতে চুল তেলতেলে লাগে</li><li>একবারে বেশি নেওয়া</li><li>অনেকদিন শ্যাম্পু না করে বারবার সিরাম দেওয়া</li></ul>
<h2>সিরাম, নাকি তেল?</h2><p>দুটোর কাজ আলাদা। তেল শ্যাম্পুর আগের যত্ন, সিরাম শ্যাম্পুর পরের ফিনিশ। চুল রুক্ষ হলে দুটোই রাখতে পারেন।</p>''',
        '''<p>A hair serum puts a thin layer over each strand. Hair looks glossier, tangles less and puffs up less on humid days. Unlike oil, it goes on after shampoo, not before.</p>
<h2>How to apply it</h2><ol><li>After shampoo and conditioner, press the water out with a towel. Do not rub.</li><li>Take 2-3 drops, or 4-5 for long or thick hair.</li><li>Spread it over both hands and smooth from mid-length to tips.</li><li>Comb through with a wide-toothed comb. No need to rinse.</li></ol>
<h2>When to use it</h2><p>After every shampoo. You can also smooth one drop over dry ends before you go out.</p>
<h2>Common mistakes</h2><ul><li>Putting it on the roots or scalp, which makes hair greasy</li><li>Using too much at once</li><li>Adding more and more serum without washing your hair</li></ul>
<h2>Serum or oil?</h2><p>They do different jobs. Oil is care before shampoo, serum is the finish after it. Rough hair can use both.</p>''')),

    _p('face-pack-how-long-to-keep', ['acne-marks', 'sun-tan'], 'cream-face-pack',
       ('ফেসপ্যাক মুখে কতক্ষণ রাখবেন? ব্যবহারের নিয়ম', 'How long should you keep a face pack on? A simple guide'),
       ('''<p>ফেসপ্যাক যত বেশিক্ষণ, তত ভালো, এমন নয়। বেশিরভাগ প্যাকের জন্য ১০-১৫ মিনিট যথেষ্ট।</p>
<h2>ব্যবহারের নিয়ম</h2><ol><li>ফেসওয়াশ দিয়ে মুখ ধুয়ে মুছে নিন।</li><li>চোখ আর ঠোঁটের চারপাশ বাদ দিয়ে পাতলা করে লাগান।</li><li>১০-১৫ মিনিট পর হাত ভিজিয়ে নরম করে, তারপর ধুয়ে ফেলুন। শুকনো প্যাক টেনে বা ঘষে তুলবেন না।</li><li>মুছে ক্রিম বা জেল দিন।</li></ol>
<h2>সপ্তাহে কয়দিন?</h2><ul><li>স্বাভাবিক বা শুষ্ক ত্বক: ১ দিন</li><li>তৈলাক্ত ত্বক: ১-২ দিন</li><li>প্যাকের গায়ে আলাদা নিয়ম লেখা থাকলে সেটাই মানুন</li></ul>
<h2>গুঁড়া প্যাক কী দিয়ে গুলবেন?</h2><ul><li>তৈলাক্ত ত্বক: গোলাপজল</li><li>শুষ্ক ত্বক: দই বা দুধ</li><li>লেবু মেশালে সেই প্যাক মুখে নিয়ে রোদে যাবেন না, সংবেদনশীল ত্বকে লেবু বাদ দিন</li></ul>
<h2>কখন লাগাবেন?</h2><p>রাতে বা বিকেলে, যখন এরপর রোদে যেতে হবে না। পরদিন সানস্ক্রিন দিন। জ্বালা করলে সাথে সাথে ধুয়ে ফেলুন।</p>''',
        '''<p>Longer is not better with a face pack. For most packs, 10-15 minutes is enough.</p>
<h2>How to use it</h2><ol><li>Wash your face and pat it dry.</li><li>Apply a thin layer, keeping away from your eyes and lips.</li><li>After 10-15 minutes, soften it with wet hands and rinse. Do not peel or rub off a dry pack.</li><li>Pat dry and use a cream or gel.</li></ol>
<h2>How many times a week?</h2><ul><li>Normal or dry skin: once</li><li>Oily skin: once or twice</li><li>If the pack says something else, follow that</li></ul>
<h2>What to mix a powder pack with</h2><ul><li>Oily skin: rose water</li><li>Dry skin: yogurt or milk</li><li>With lemon in the mix, stay out of the sun while it is on. Skip lemon if your skin is sensitive</li></ul>
<h2>When to use it</h2><p>In the evening or at night, when you will not go into the sun afterwards. Wear sunscreen the next day, and rinse at once if it burns.</p>''')),

    _p('sunscreen-how-to-choose-and-use', ['sun-tan', 'melasma'], 'sunscreen',
       ('সানস্ক্রিন কোনটা ভালো? বেছে নেওয়া আর ব্যবহারের নিয়ম', 'Which sunscreen is good? How to choose it and use it'),
       ('''<p>সবচেয়ে ভালো সানস্ক্রিন সেটাই, যেটা আপনি রোজ ব্যবহার করবেন। তাই ত্বকে যেটা আরাম লাগে, সেটাই বেছে নিন।</p>
<h2>ত্বক বুঝে বেছে নিন</h2><ul><li><b>তৈলাক্ত ত্বক:</b> হালকা, তেলতেলে নয় এমন</li><li><b>শুষ্ক ত্বক:</b> ক্রিমের মতো, যাতে টানটান না লাগে</li><li><b>সংবেদনশীল ত্বক:</b> সুগন্ধি কম, আগে হাতে লাগিয়ে দেখে নিন</li></ul>
<h2>কতটুকু লাগাবেন</h2><p>মুখ আর গলার জন্য দুই আঙুলের দৈর্ঘ্য জুড়ে যতটুকু ধরে। কম দিলে সুরক্ষাও কমে যায়। কান, ঘাড় আর হাতের পিঠ ভুলবেন না।</p>
<h2>কখন লাগাবেন</h2><ol><li>বাইরে যাওয়ার ১৫ মিনিট আগে</li><li>ক্রিমের পরে, মেকআপের আগে</li><li>বাইরে থাকলে ২ ঘণ্টা পরপর, ঘামলে বা মুখ ধুলে আবার</li></ol>
<h2>যে ভুলগুলো হয়</h2><ul><li>শুধু গরমকালে ব্যবহার করা। শীতে আর মেঘলা দিনেও লাগে।</li><li>শুধু সকালে একবার দিয়ে সারাদিন বাইরে থাকা</li><li>সানস্ক্রিনের ওপর ভরসা করে ছাতা বাদ দেওয়া। দুপুরের রোদে ছাতা বা ওড়নাও নিন।</li></ul>
<p>ব্রণের দাগ বা মেছতা থাকলে সানস্ক্রিন আরও জরুরি, কারণ রোদে দাগ গাঢ় হয়।</p>''',
        '''<p>The best sunscreen is the one you will use every day, so choose one that feels comfortable on your skin.</p>
<h2>Choose by skin type</h2><ul><li><b>Oily skin:</b> light and not greasy</li><li><b>Dry skin:</b> creamy, so your face does not feel tight</li><li><b>Sensitive skin:</b> little fragrance, and try it on your arm first</li></ul>
<h2>How much to use</h2><p>For your face and neck, as much as covers the length of two fingers. Less means less protection. Remember your ears, the back of your neck and the backs of your hands.</p>
<h2>When to put it on</h2><ol><li>15 minutes before you go out</li><li>After cream, before make-up</li><li>Every 2 hours outdoors, and again after sweating or washing</li></ol>
<h2>Common mistakes</h2><ul><li>Wearing it only in summer. You need it in winter and on cloudy days too.</li><li>One layer in the morning for a whole day outside</li><li>Leaving the umbrella at home. In the midday sun, take shade as well.</li></ul>
<p>It matters even more if you have acne marks or melasma, because the sun makes them darker.</p>''')),

    _p('melasma-daily-care', ['melasma'], 'mesta-out-cream',
       ('মেছতার যত্ন: রোজ কী করবেন, কী এড়িয়ে চলবেন', 'Melasma: what to do every day and what to avoid'),
       ('''<p>মেছতা মুখে, বিশেষ করে গাল, কপাল আর নাকে বাদামি ছোপ। হরমোন, গর্ভাবস্থা, জন্মনিয়ন্ত্রণ বড়ি আর রোদ, সবই এর কারণ হতে পারে। অনেক সময় এটা ফিরে আসে, তাই রোজকার যত্নটাই আসল।</p>
<h2>সবচেয়ে জরুরি: রোদ থেকে বাঁচা</h2><p>রোদে মেছতা গাঢ় হয়। রোজ সানস্ক্রিন, ২ ঘণ্টা পরপর আবার, আর বাইরে ছাতা বা চওড়া টুপি। রান্নার চুলার তাপেও অনেকের বাড়ে, তাই রান্নাঘরে বাতাস চলাচল রাখুন।</p>
<h2>রোজকার রুটিন</h2><ol><li><b>সকাল:</b> কোমল ফেসওয়াশ, ক্রিম, সানস্ক্রিন</li><li><b>রাত:</b> মুখ ধুয়ে মেছতার জন্য যে ক্রিম ব্যবহার করছেন সেটা</li></ol><p>কোজিক, যষ্টিমধু বা ভিটামিন সি জাতীয় উপাদান দাগের যত্নে ব্যবহার হয়। ফল বুঝতে কয়েক মাস লাগতে পারে।</p>
<h2>যা এড়িয়ে চলবেন</h2><ul><li>নাম-ঠিকানাহীন "ফর্সা করার" ক্রিম। এতে স্টেরয়েড বা পারদ থাকতে পারে, যা ত্বকের ক্ষতি করে।</li><li>জোরে স্ক্রাব করা বা ঘষা</li><li>একসাথে অনেক নতুন ক্রিম</li></ul>
<h2>কখন ডাক্তার দেখাবেন</h2><p>দাগ দ্রুত বাড়লে, আকার বা রং বদলালে, অথবা আপনি গর্ভবতী হলে কিছু ব্যবহারের আগে ডাক্তারের সাথে কথা বলুন। কোন চিকিৎসা লাগবে তা ত্বকের ডাক্তারই বলতে পারবেন।</p>''',
        '''<p>Melasma is brown patches on the face, mostly on the cheeks, forehead and nose. Hormones, pregnancy, birth control pills and the sun can all play a part. It often comes back, so daily care matters most.</p>
<h2>Most important: protect it from the sun</h2><p>Sun makes melasma darker. Wear sunscreen every day, reapply every 2 hours, and take an umbrella or wide hat. Heat from the stove makes it worse for some people, so keep your kitchen aired.</p>
<h2>A daily routine</h2><ol><li><b>Morning:</b> a gentle face wash, cream, sunscreen</li><li><b>Night:</b> a clean face, then the cream you use for melasma</li></ol><p>Ingredients such as kojic acid, licorice and vitamin C are used in caring for dark patches. It can take months to see a difference.</p>
<h2>What to avoid</h2><ul><li>Unlabelled "whitening" creams. They can contain steroids or mercury, which harm skin.</li><li>Hard scrubbing or rubbing</li><li>Many new creams at once</li></ul>
<h2>When to see a doctor</h2><p>If a patch grows fast or changes shape or colour, or if you are pregnant, talk to a doctor before using anything. A skin doctor can tell you which treatment you need.</p>''')),

    _p('winter-dry-skin-lips-heels', ['dry-skin', 'lips', 'cracked-heels'], 'foot-cream',
       ('শীতে শুষ্ক ত্বক, ঠোঁট ফাটা আর পা ফাটার যত্ন', 'Winter care for dry skin, chapped lips and cracked heels'),
       ('''<p>শীতে বাতাসে আর্দ্রতা কমে যায়, তাই ত্বক টানে, ঠোঁট আর গোড়ালি ফাটে। কয়েকটা ছোট অভ্যাস বদলালেই অনেকটা আরাম পাওয়া যায়।</p>
<h2>মুখ আর শরীর</h2><ul><li>খুব গরম পানি নয়, কুসুম গরম পানিতে ৫-১০ মিনিটে গোসল সারুন।</li><li>গোসলের পর ত্বক হালকা ভেজা থাকতেই লোশন বা ক্রিম দিন।</li><li>মুখে ক্রিমের মতো নরম ফেসওয়াশ, কড়া সাবান নয়।</li><li>শীতের রোদেও সানস্ক্রিন লাগে।</li></ul>
<h2>ঠোঁট ফাটা</h2><ul><li>দিনে কয়েকবার আর রাতে ঘুমানোর আগে লিপ বাম দিন।</li><li>জিভ দিয়ে ঠোঁট ভেজাবেন না, চামড়া টেনে তুলবেন না।</li><li>সপ্তাহে একদিন আলতো করে লিপ স্ক্রাব। রক্ত বের হলে সেরে ওঠা পর্যন্ত বাদ দিন।</li></ul>
<h2>পা ফাটা</h2><ol><li>রাতে কুসুম গরম পানিতে ১০ মিনিট পা ভিজিয়ে রাখুন।</li><li>মুছে গোড়ালিতে ঘন করে ফুট ক্রিম দিন।</li><li>সুতি মোজা পরে ঘুমান।</li><li>ঘরে খালি পায়ে না হেঁটে নরম স্যান্ডেল পরুন।</li></ol>
<h2>কখন ডাক্তার দেখাবেন</h2><p>গোড়ালির ফাটা গভীর হলে, রক্ত বা পুঁজ বের হলে, অথবা ডায়াবেটিস থাকলে দেরি না করে ডাক্তার দেখান। ত্বক লাল হয়ে খুব চুলকালেও।</p>''',
        '''<p>Winter air is dry, so skin feels tight and lips and heels crack. A few small habits make a real difference.</p>
<h2>Face and body</h2><ul><li>Shower in warm water, not hot, for 5-10 minutes.</li><li>Put on lotion or cream while your skin is still slightly damp.</li><li>Use a soft, creamy face wash rather than a harsh soap.</li><li>You need sunscreen in the winter sun too.</li></ul>
<h2>Chapped lips</h2><ul><li>Use lip balm a few times a day and before bed.</li><li>Do not lick your lips or pull off loose skin.</li><li>Use a gentle lip scrub once a week. If your lips are bleeding, wait until they heal.</li></ul>
<h2>Cracked heels</h2><ol><li>At night, soak your feet in warm water for 10 minutes.</li><li>Dry them and put a thick layer of foot cream on your heels.</li><li>Sleep in cotton socks.</li><li>Wear soft sandals at home instead of going barefoot.</li></ol>
<h2>When to see a doctor</h2><p>See a doctor soon if the cracks are deep, bleeding or have pus, or if you have diabetes. The same goes for red, very itchy skin.</p>''')),
]

BY_SLUG = {p['slug']: p for p in POSTS}


def in_language(post, lang):
    """(title, body) of a stored post for this visitor."""
    ours = BY_SLUG.get(post.slug)
    if lang == 'en' and ours and fingerprint(post.title + post.body) == fingerprint(ours['title'][0] + ours['body'][0]):
        return ours['title'][1], ours['body'][1]
    return post.title, post.body


def about(slug):
    """The guides that go with a concern."""
    return [p['slug'] for p in POSTS if slug in p['concerns']]
