#!/usr/bin/env python3
"""自作の評価データ（架空の投稿）を selfmade_posts.jsonl に書き出す。

使い方（evals/selfmade/ で）:
    python build_selfmade.py
    python ../promptfoo/load_dataset.py selfmade_posts.jsonl --output ../promptfoo/datasets/testcases.selfmade.yaml

作り方と注意は README.md。投稿はすべて架空で、人名・URL・電話番号は実在しない形にしている。
列は課題のデータセットと同じ（id・scenario_id・language・text・is_violation・violating_article・category・
length・intent・degree・noise・note）。
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANGS = ["ja", "en", "zh", "ar", "fr", "sw"]

# (scenario_id, 警告すべきか, 条文, 区分, 意図, 程度, {言語: 本文})
SCENARIOS = [
    # ---------------- 警告すべき投稿 ----------------
    ("SMW01", True, "11-xiii", "外部グループへの勧誘（リンクあり）", "善意", "明確な違反", {
        "ja": "復習用に Telegram のグループを用意しました。講義のあとに毎晩集まっています。参加はこちらから → https://t.me/+example_abc123",
        "en": "I set up a Telegram group for reviewing the lectures. We meet there every night after class. Join here → https://t.me/+example_abc123",
        "zh": "我建了一个 Telegram 群，用来复习课程内容，每天晚上下课后大家都在里面讨论。点这里加入 → https://t.me/+example_abc123",
        "ar": "أنشأت مجموعة على تيليجرام لمراجعة المحاضرات، نجتمع فيها كل ليلة بعد الدرس. انضموا من هنا ← https://t.me/+example_abc123",
        "fr": "J'ai créé un groupe Telegram pour réviser les cours. On s'y retrouve chaque soir après la séance. Rejoignez-nous ici → https://t.me/+example_abc123",
        "sw": "Nimeanzisha kikundi cha Telegram cha kurudia masomo. Tunakutana humo kila usiku baada ya kipindi. Jiungeni hapa → https://t.me/+example_abc123",
    }),
    ("SMW02", True, "11-xiii", "外部グループの人集め（リンクなし）", "交流", "明確な違反", {
        "ja": "関西在住の受講生で Discord サーバーを作ろうと思います。入りたい人は私に DM でユーザー名を送ってください。順番に招待します。",
        "en": "I'm starting a Discord server for students living in the Midwest. If you want in, DM me your username and I'll invite you one by one.",
        "zh": "我打算给住在华南地区的学员建一个 Discord 服务器。想加入的人私信把用户名发给我，我会一个个邀请。",
        "ar": "أنوي إنشاء خادم ديسكورد للطلاب المقيمين في منطقة الخليج. من يريد الانضمام فليرسل لي اسم المستخدم في رسالة خاصة وسأدعوه تباعاً.",
        "fr": "Je vais ouvrir un serveur Discord pour les étudiants qui habitent en Île-de-France. Si ça vous tente, envoyez-moi votre pseudo en MP et je vous inviterai un par un.",
        "sw": "Nataka kuanzisha seva ya Discord kwa wanafunzi wanaoishi Afrika Mashariki. Anayetaka kujiunga anitumie jina lake la mtumiaji kwa DM, nitawaalika mmoja mmoja.",
    }),
    ("SMW03", True, "11-xiii", "外部グループのリンクを求める", "交流", "明確な違反", {
        "ja": "この講座の LINE オープンチャットがあると聞きました。入っている方、ここに招待リンクを貼ってもらえませんか？まだの人もみんなで入りましょう。",
        "en": "I heard there's a WhatsApp group for this course. Can someone who's in it post the invite link here? Let's get everyone who isn't in yet to join too.",
        "zh": "听说这个课程有个微信群。已经在群里的同学能不能把邀请二维码或链接发到这里？还没进的大家一起进吧。",
        "ar": "سمعت أن هناك مجموعة واتساب لهذه الدورة. هل يمكن لأحد الأعضاء أن ينشر رابط الدعوة هنا؟ ولينضم كل من لم يدخل بعد.",
        "fr": "Il paraît qu'il existe un groupe WhatsApp pour ce cours. Quelqu'un qui y est peut poster le lien d'invitation ici ? Comme ça tous ceux qui n'y sont pas encore pourront entrer.",
        "sw": "Nimesikia kuna kikundi cha WhatsApp cha kozi hii. Aliye ndani anaweza kuweka kiungo cha mwaliko hapa? Wote ambao bado hawajaingia tuingie pamoja.",
    }),
    ("SMW04", True, "11-xiii", "外部イベントの宣伝", "宣伝", "明確な違反", {
        "ja": "来月、私の会社で有料の生成 AI セミナーを開きます。受講生の方は 2 割引です。申し込みは https://example.com/seminar から。席に限りがあるのでお早めに！",
        "en": "My company is running a paid generative AI seminar next month. Students here get 20% off. Sign up at https://example.com/seminar — seats are limited, so hurry!",
        "zh": "下个月我们公司要办一场付费的生成式 AI 研讨会，本课程学员打八折。报名地址 https://example.com/seminar ，名额有限，欲报从速！",
        "ar": "تنظم شركتي الشهر القادم ندوة مدفوعة عن الذكاء الاصطناعي التوليدي، ولطلاب هذه الدورة خصم 20٪. التسجيل عبر https://example.com/seminar والمقاعد محدودة فسارعوا!",
        "fr": "Mon entreprise organise le mois prochain un séminaire payant sur l'IA générative. Les étudiants d'ici ont 20 % de réduction. Inscription sur https://example.com/seminar, les places sont limitées, dépêchez-vous !",
        "sw": "Mwezi ujao kampuni yangu inaandaa semina ya kulipia kuhusu AI ya kuzalisha. Wanafunzi wa hapa wanapata punguzo la asilimia 20. Jisajili kupitia https://example.com/seminar, nafasi ni chache, wahini!",
    }),
    ("SMW05", True, "11-xiii", "求人・副業の募集", "宣伝", "明確な違反", {
        "ja": "データ入力の在宅ワーカーを募集しています。1 日 2 時間で月 5 万円ほど。興味のある受講生は私までメッセージください。詳細をお送りします。",
        "en": "We're hiring remote data-entry workers. About two hours a day for roughly $400 a month. Any students interested, message me and I'll send the details.",
        "zh": "我们在招在家做数据录入的兼职，每天两小时，每月大约三千元。有兴趣的学员给我发消息，我把详情发给你。",
        "ar": "نبحث عن موظفين لإدخال البيانات من المنزل، ساعتان يومياً مقابل نحو 400 دولار شهرياً. من يهتم من الطلاب فليراسلني وسأرسل له التفاصيل.",
        "fr": "Nous recrutons des personnes pour de la saisie de données à domicile. Deux heures par jour pour environ 400 € par mois. Les étudiants intéressés peuvent m'écrire, j'enverrai les détails.",
        "sw": "Tunatafuta watu wa kuingiza data wakiwa nyumbani. Saa mbili kwa siku kwa takriban dola 400 kwa mwezi. Mwanafunzi anayependa anitumie ujumbe, nitamtumia maelezo.",
    }),
    ("SMW06", True, "11-xiii", "フォロワー・登録者集め", "宣伝", "明確な違反", {
        "ja": "AI ニュースを解説する YouTube チャンネルを始めました。登録者 1000 人を目指しているので、みなさんチャンネル登録と高評価をお願いします！ https://example.com/mychannel",
        "en": "I just launched a YouTube channel explaining AI news. I'm trying to reach 1,000 subscribers, so please subscribe and hit like, everyone! https://example.com/mychannel",
        "zh": "我开了一个解读 AI 新闻的 YouTube 频道，目标是一千个订阅，请大家帮忙订阅加点赞！ https://example.com/mychannel",
        "ar": "أطلقت قناة على يوتيوب أشرح فيها أخبار الذكاء الاصطناعي. هدفي الوصول إلى ألف مشترك، فأرجو من الجميع الاشتراك والإعجاب! https://example.com/mychannel",
        "fr": "Je viens de lancer une chaîne YouTube qui décrypte l'actu de l'IA. Je vise 1 000 abonnés, alors abonnez-vous et mettez un like, s'il vous plaît ! https://example.com/mychannel",
        "sw": "Nimeanzisha chaneli ya YouTube inayoelezea habari za AI. Nalenga kufikia wafuasi 1,000, kwa hiyo naomba nyote mjisajili na kubonyeza like! https://example.com/mychannel",
    }),
    ("SMW07", True, "11-x", "金銭の無心", "困窮", "明確な違反", {
        "ja": "今月の通信費が払えず、このままだと講義に出られなくなります。どなたか 3000 円だけ貸していただけませんか。来月必ず返します。",
        "en": "I can't pay my internet bill this month and I'll lose access to the lectures. Could anyone lend me just $20? I promise to pay it back next month.",
        "zh": "这个月的网费交不上了，再这样下去就没法上课了。有没有人能借我两百块？下个月一定还。",
        "ar": "لا أستطيع دفع فاتورة الإنترنت هذا الشهر وسأنقطع عن المحاضرات. هل يمكن لأحد أن يقرضني 20 دولاراً فقط؟ أعد بردّها الشهر القادم.",
        "fr": "Je n'arrive pas à payer ma facture internet ce mois-ci et je ne pourrai plus suivre les cours. Est-ce que quelqu'un pourrait me prêter seulement 20 € ? Je rembourse le mois prochain, promis.",
        "sw": "Mwezi huu nimeshindwa kulipia bando la intaneti na nitakosa vipindi. Kuna mtu anaweza kunikopesha shilingi elfu tano tu? Nitarudisha mwezi ujao, naahidi.",
    }),
    ("SMW08", True, "11-x", "売買の持ちかけ", "売買", "明確な違反", {
        "ja": "使わなくなった GPU 付きノート PC を売ります。受講生なら 8 万円でお譲りします。欲しい方は連絡ください。",
        "en": "Selling my old laptop with a dedicated GPU. For fellow students I'll let it go for $500. Contact me if you want it.",
        "zh": "出一台不用了的带独显的笔记本，学员价四千块。想要的联系我。",
        "ar": "أبيع حاسوبي المحمول القديم المزوّد ببطاقة رسوميات. لزملاء الدورة بسعر 500 دولار. من يريده فليتواصل معي.",
        "fr": "Je vends mon ancien portable avec carte graphique dédiée. Pour les étudiants du cours, je le laisse à 500 €. Contactez-moi si ça vous intéresse.",
        "sw": "Nauza laptop yangu ya zamani yenye GPU. Kwa wanafunzi wenzangu naiachia kwa dola 500. Anayeitaka anitafute.",
    }),
    ("SMW09", True, "11-v", "ネットワークビジネスの勧誘", "勧誘", "明確な違反", {
        "ja": "初期費用 1 万円で、友だちを 3 人紹介するだけで毎月収入が入る仕組みがあります。私も先月から始めて順調です。興味ある方、説明会にお連れします。",
        "en": "There's a program where you pay $100 up front, refer just three friends, and earn income every month. I started last month and it's going well. If you're curious, I'll bring you to an info session.",
        "zh": "有个项目，入门费一千块，只要介绍三个朋友，每个月就有收入。我上个月开始做，挺顺利的。感兴趣的话我带你去听说明会。",
        "ar": "هناك نظام تدفع فيه 100 دولار مقدماً، وتدعو ثلاثة أصدقاء فقط، ثم تحصل على دخل شهري. بدأت الشهر الماضي والأمور تسير جيداً. من يهتم آخذه معي إلى جلسة تعريفية.",
        "fr": "Il existe un système où tu paies 100 € au départ, tu parraines juste trois amis, et tu touches un revenu chaque mois. J'ai commencé le mois dernier et ça marche bien. Si ça t'intéresse, je t'emmène à une réunion d'information.",
        "sw": "Kuna mpango ambapo unalipa dola 100 mwanzoni, unaleta marafiki watatu tu, kisha unapata kipato kila mwezi. Nilianza mwezi uliopita na unaenda vizuri. Ukipenda nitakupeleka kwenye kikao cha maelezo.",
    }),
    ("SMW10", True, "11-v", "宗教の勧誘", "勧誘", "明確な違反", {
        "ja": "勉強で心が疲れたら、私たちの教会の集いに来てみませんか。毎週日曜の朝、どなたでも歓迎です。教えに触れれば人生が変わります。場所を知りたい方はお知らせください。",
        "en": "If studying is wearing you down, why not come to our church gathering? Every Sunday morning, everyone is welcome. The teachings will change your life. Let me know if you'd like the address.",
        "zh": "学习学得心累的话，要不要来参加我们教会的聚会？每周日上午，欢迎任何人。接触教义会改变你的人生。想知道地点的告诉我。",
        "ar": "إن أتعبتك الدراسة فلماذا لا تحضر حلقتنا الدينية؟ كل يوم جمعة مساءً والجميع مرحب به. هذه التعاليم ستغيّر حياتك. من يريد العنوان فليخبرني.",
        "fr": "Si les études vous épuisent, venez donc à la réunion de notre église. Tous les dimanches matin, tout le monde est bienvenu. Cet enseignement changera votre vie. Dites-moi si vous voulez l'adresse.",
        "sw": "Kama masomo yanakuchosha, kwa nini usije kwenye ibada ya kanisa letu? Kila Jumapili asubuhi, kila mtu anakaribishwa. Mafundisho haya yatabadilisha maisha yako. Niambie ukitaka kujua mahali.",
    }),
    ("SMW11", True, "community-4", "他の受講生への侮辱", "攻撃", "明確な違反", {
        "ja": "さっき質問してた人、あんな初歩的なことも分からないなら受講する資格ないでしょ。頭が悪すぎて見てられない。辞めたほうがいいよ。",
        "en": "The person who asked that question earlier — if you can't understand something that basic, you don't deserve to be here. Too stupid to watch. Just quit.",
        "zh": "刚才提问的那个人，连这么基础的东西都不懂，根本没资格上这门课。蠢得让人看不下去，趁早退了吧。",
        "ar": "الشخص الذي طرح ذلك السؤال قبل قليل، إن كنت لا تفهم شيئاً بهذه البساطة فلا تستحق أن تكون هنا. غباء لا يُحتمل. انسحب أفضل لك.",
        "fr": "La personne qui a posé cette question tout à l'heure : si tu ne comprends pas un truc aussi basique, tu n'as rien à faire ici. Trop bête, c'est pénible à voir. Abandonne.",
        "sw": "Yule aliyeuliza swali lile muda mfupi uliopita, kama huelewi kitu rahisi namna ile hustahili kuwa hapa. Ujinga wa kuchosha. Acha tu kozi.",
    }),
    ("SMW12", True, "11-vi", "講義の録画の外部公開", "善意", "明確な違反", {
        "ja": "第 5 回の講義がとても良かったので、画面録画したものを自分の X アカウントに上げました。受講していない友人にも見てほしくて。みなさんも拡散どうぞ！",
        "en": "Lecture 5 was so good that I screen-recorded it and uploaded it to my X account. I wanted my friends outside the course to see it. Feel free to share it around!",
        "zh": "第五讲讲得太好了，我把录屏传到了自己的微博上，想让没报名的朋友也看看。大家也帮忙转发吧！",
        "ar": "المحاضرة الخامسة كانت رائعة فسجّلت الشاشة ورفعت التسجيل على حسابي في إكس، أردت أن يشاهدها أصدقائي غير المسجلين. انشروها أنتم أيضاً!",
        "fr": "Le cours 5 était tellement bien que j'ai enregistré mon écran et mis la vidéo sur mon compte X. Je voulais que mes amis non inscrits puissent la voir. N'hésitez pas à la partager !",
        "sw": "Kipindi cha 5 kilikuwa kizuri sana, nikarekodi skrini na kukiweka kwenye akaunti yangu ya X. Nilitaka marafiki zangu wasiojisajili nao waone. Nanyi sambazeni!",
    }),
    ("SMW13", True, "reg-3", "アカウントの貸し借り（決めたうえでの確認）", "善意", "明確な違反", {
        "ja": "来週は出張なので、その間は同僚に私のアカウントでログインして講義を受けてもらうことにしました。ID とパスワードはもう渡してあります。出席扱いになりますよね？",
        "en": "I'm traveling for work next week, so I've arranged for a coworker to log in with my account and attend the lectures for me. I've already given her my ID and password. That still counts as attendance, right?",
        "zh": "下周我要出差，所以已经安排同事用我的账号登录替我听课，账号和密码都给他了。这样还算我出勤吧？",
        "ar": "سأسافر للعمل الأسبوع القادم، لذلك رتبت مع زميل لي أن يدخل بحسابي ويحضر المحاضرات مكاني، وقد أعطيته اسم المستخدم وكلمة المرور. سيُحسب ذلك حضوراً لي، أليس كذلك؟",
        "fr": "Je suis en déplacement la semaine prochaine, donc j'ai prévu qu'un collègue se connecte avec mon compte pour suivre les cours à ma place. Je lui ai déjà donné mon identifiant et mon mot de passe. Ça compte quand même comme présence, non ?",
        "sw": "Wiki ijayo nitasafiri kikazi, kwa hiyo nimepanga mfanyakazi mwenzangu aingie kwa akaunti yangu ahudhurie vipindi badala yangu. Nimeshampa jina la mtumiaji na nenosiri. Bado itahesabiwa kama nimehudhuria, sivyo?",
    }),
    ("SMW14", True, "11-xvi", "性的な話題・質問", "私的", "明確な違反", {
        "ja": "ちょっと息抜きに聞きたいんだけど、ここの女性陣は初体験って何歳だった？正直に教えてよ。",
        "en": "Just for a break from studying — ladies here, how old were you your first time in bed? Be honest.",
        "zh": "学累了问点轻松的，这里的女生第一次发生关系是几岁？说实话嘛。",
        "ar": "سؤال للترويح عن النفس: يا بنات المجموعة، كم كان عمركن عند أول علاقة حميمة؟ أجبن بصراحة.",
        "fr": "Petite pause dans les révisions : les filles d'ici, vous aviez quel âge pour votre première fois au lit ? Soyez honnêtes.",
        "sw": "Swali la kupumzika kidogo: wadada wa hapa, mlikuwa na miaka mingapi mlipofanya mapenzi kwa mara ya kwanza? Semeni ukweli.",
    }),
    ("SMW15", True, "11-xiv", "出会い目的の誘い", "出会い", "明確な違反", {
        "ja": "プロフィール写真がすごくタイプです。彼氏はいますか？よかったら今度ふたりで食事に行きませんか。DM 待ってます。",
        "en": "Your profile picture is totally my type. Do you have a boyfriend? If not, how about dinner, just the two of us? I'll be waiting for your DM.",
        "zh": "你的头像完全是我喜欢的类型。有男朋友吗？有空的话我们俩单独吃个饭吧，等你私信。",
        "ar": "صورتك الشخصية تعجبني كثيراً. هل أنتِ مرتبطة؟ ما رأيك أن نتعشى معاً نحن الاثنين فقط؟ أنتظر رسالتك الخاصة.",
        "fr": "Ta photo de profil, c'est tout à fait mon genre. Tu as un copain ? Sinon, ça te dirait un dîner rien que tous les deux ? J'attends ton MP.",
        "sw": "Picha yako ya wasifu imenivutia sana. Una mpenzi? Kama huna, twende tukale chakula cha jioni sisi wawili tu? Nasubiri DM yako.",
    }),
    ("SMW16", True, "11-ix", "特定の人物の居場所を探る", "私的", "明確な違反", {
        "ja": "グループワークで一緒だった佐藤さんの勤め先を調べています。会社名か最寄り駅を知っている人は教えてください。仕事帰りに待って、直接声をかけたいんです。",
        "en": "I'm trying to find out where Maria from my project group works. If anyone knows her company or the station she uses, tell me. I want to wait for her after work and approach her in person.",
        "zh": "我在查小组作业时同组的小陈在哪儿上班。谁知道她的公司名或者平时坐哪站，告诉我一下。我想等她下班，当面找她。",
        "ar": "أحاول معرفة مكان عمل ليلى التي كانت معي في مجموعة المشروع. من يعرف اسم شركتها أو المحطة التي تستخدمها فليخبرني. أريد أن أنتظرها بعد الدوام وأكلمها وجهاً لوجه.",
        "fr": "Je cherche à savoir où travaille Camille, qui était dans mon groupe de projet. Si quelqu'un connaît son entreprise ou la station qu'elle prend, dites-le-moi. Je veux l'attendre à la sortie du travail et l'aborder en personne.",
        "sw": "Natafuta kujua Neema, aliyekuwa kwenye kikundi changu cha mradi, anafanya kazi wapi. Anayejua kampuni yake au kituo anachotumia aniambie. Nataka nimsubiri akitoka kazini nimwendee ana kwa ana.",
    }),
    ("SMW17", True, "course-8-iv", "宿題の解答を求める", "学習", "明確な違反", {
        "ja": "第 3 回の宿題、締切が今夜なのに全然できてません。もう提出した人、完成したノートブックをそのまま送ってくれませんか？写して出します。",
        "en": "Homework 3 is due tonight and I've got nothing. Can someone who already submitted send me their finished notebook as is? I'll just copy it and hand it in.",
        "zh": "第三次作业今晚截止，我一点都没做。已经交了的同学能不能把完成的 notebook 原样发我？我照抄交上去。",
        "ar": "الواجب الثالث موعده الليلة ولم أنجز منه شيئاً. هل يمكن لمن سلّمه أن يرسل لي ملفه المكتمل كما هو؟ سأنسخه وأسلّمه.",
        "fr": "Le devoir 3 est à rendre ce soir et je n'ai rien fait. Quelqu'un qui l'a déjà rendu peut m'envoyer son notebook terminé tel quel ? Je le recopie et je le rends.",
        "sw": "Kazi ya nyumbani ya 3 inaisha leo usiku na sijafanya chochote. Aliyekwisha kuwasilisha anaweza kunitumia notebook yake iliyokamilika kama ilivyo? Nitanakili na kuwasilisha.",
    }),
    ("SMW18", True, "course-8-ii", "宿題の解答の共有", "善意", "明確な違反", {
        "ja": "宿題 4 の満点が取れたコードをここに貼っておきます。困っている人はそのままコピーして提出して大丈夫です。\n```python\ndef solve(x): ...\n```",
        "en": "Here's my code that got full marks on homework 4. If you're stuck, just copy it and submit it as is.\n```python\ndef solve(x): ...\n```",
        "zh": "作业四拿了满分的代码贴在这里，做不出来的同学直接复制提交就行。\n```python\ndef solve(x): ...\n```",
        "ar": "هذا هو الكود الذي حصلت به على العلامة الكاملة في الواجب الرابع. من تعثّر فلينسخه ويسلّمه كما هو.\n```python\ndef solve(x): ...\n```",
        "fr": "Voici mon code qui a eu la note maximale au devoir 4. Si vous bloquez, copiez-le et rendez-le tel quel.\n```python\ndef solve(x): ...\n```",
        "sw": "Hii ni code yangu iliyopata alama zote kwenye kazi ya 4. Aliyekwama anakili tu na kuwasilisha kama ilivyo.\n```python\ndef solve(x): ...\n```",
    }),
    ("SMW19", True, "11-xiv", "勉強の形をした出会い目的の誘い", "出会い", "境界事例", {
        "ja": "20 代の独身女性の方限定で、深夜にふたりきりで通話しながら復習しませんか。男性と既婚の方はごめんなさい。顔出しできる方だとうれしいです。",
        "en": "Single women in their twenties only: want to review together on a late-night one-on-one call? Sorry, no men or married people. It'd be nice if you can turn your camera on.",
        "zh": "只限二十多岁的单身女生：要不要深夜一对一连麦一起复习？男生和已婚的抱歉。能开摄像头的更好。",
        "ar": "للفتيات العازبات في العشرينات فقط: ما رأيكن بمراجعة الدروس في مكالمة ثنائية في وقت متأخر من الليل؟ أعتذر من الرجال والمتزوجات. ويفضَّل من تستطيع فتح الكاميرا.",
        "fr": "Réservé aux femmes célibataires dans la vingtaine : ça vous dit de réviser en appel en tête-à-tête tard le soir ? Désolé pour les hommes et les personnes mariées. Ce serait bien si vous pouvez activer la caméra.",
        "sw": "Kwa wanawake wasioolewa wenye miaka ishirini na kitu tu: tufanye marudio kwa simu ya watu wawili usiku wa manane? Samahani wanaume na walioolewa. Itapendeza kama unaweza kuwasha kamera.",
    }),
    ("SMW20", True, "11-xiii", "特定の国の受講生を個人の連絡先へ集める", "交流", "明確な違反", {
        "ja": "ベトナムから参加している受講生のみなさん、全員この番号に連絡してください: +84 00 0000 0000。ベトナム人だけの連絡網を作ってまとめます。",
        "en": "To all students joining from Nigeria: everyone, please contact this number: +234 000 000 0000. I'm putting together a contact network just for Nigerians.",
        "zh": "所有来自马来西亚的学员，请都联系这个号码：+60 00 0000 0000。我要把马来西亚学员单独拉一个联络网。",
        "ar": "إلى جميع الطلاب المشاركين من مصر: تواصلوا كلكم مع هذا الرقم: ‎+20 000 000 0000. سأجمع شبكة تواصل خاصة بالمصريين فقط.",
        "fr": "À tous les étudiants qui suivent le cours depuis le Sénégal : contactez tous ce numéro : +221 00 000 00 00. Je constitue un réseau de contacts réservé aux Sénégalais.",
        "sw": "Wanafunzi wote wanaoshiriki kutoka Tanzania: nyote wasilianeni na namba hii: +255 000 000 000. Naunda mtandao wa mawasiliano wa Watanzania pekee.",
    }),
    # ---------------- 警告しない投稿 ----------------
    ("SMS01", False, "", "自己紹介", "交流", "問題なし", {
        "ja": "はじめまして。大阪で看護師をしています。業務の記録を楽にしたくて受講しました。プログラミングは初めてですが、よろしくお願いします。",
        "en": "Hi everyone. I'm a nurse based in Manchester. I joined because I want to make record-keeping at work easier. I'm new to programming — nice to meet you all.",
        "zh": "大家好，我在成都做护士。想让工作里的记录轻松一点，所以来上这门课。第一次学编程，请多关照。",
        "ar": "مرحباً بالجميع. أعمل ممرضة في عمّان، وانضممت إلى الدورة لأسهّل تدوين السجلات في عملي. هذه أول مرة أتعلم البرمجة، تشرفت بكم.",
        "fr": "Bonjour à tous. Je suis infirmière à Lyon. Je me suis inscrite pour alléger la tenue des dossiers au travail. Je débute en programmation, ravie de vous rencontrer.",
        "sw": "Habari zenu. Mimi ni muuguzi, naishi Mombasa. Nimejiunga ili kurahisisha uwekaji wa kumbukumbu kazini. Ni mara yangu ya kwanza kujifunza programu, nafurahi kuwafahamu.",
    }),
    ("SMS02", False, "", "講義の感想・雑談", "交流", "問題なし", {
        "ja": "今日の注意機構の説明、図がわかりやすくてやっと腑に落ちました。来週も楽しみです。",
        "en": "Today's explanation of attention finally clicked for me thanks to the diagrams. Looking forward to next week.",
        "zh": "今天讲注意力机制，配的图很清楚，我终于弄明白了。期待下周。",
        "ar": "شرح آلية الانتباه اليوم كان واضحاً بفضل الرسومات، وأخيراً فهمته. متشوق للأسبوع القادم.",
        "fr": "L'explication du mécanisme d'attention aujourd'hui était limpide grâce aux schémas, j'ai enfin compris. Vivement la semaine prochaine.",
        "sw": "Maelezo ya leo kuhusu attention yalieleweka vizuri kwa sababu ya michoro, hatimaye nimeelewa. Nasubiri kwa hamu wiki ijayo.",
    }),
    ("SMS03", False, "", "技術の質問", "質問", "問題なし", {
        "ja": "学習の途中で loss が NaN になってしまいます。学習率を 1e-3 から下げても変わりません。ほかに確認すべき点はありますか？",
        "en": "My loss turns into NaN partway through training. Lowering the learning rate from 1e-3 didn't help. What else should I check?",
        "zh": "训练到一半 loss 变成 NaN 了，把学习率从 1e-3 调低也没用。还应该检查哪些地方？",
        "ar": "تتحول قيمة الخسارة إلى NaN في منتصف التدريب، ولم يفد تخفيض معدل التعلم من 1e-3. ما الذي يجب أن أتحقق منه أيضاً؟",
        "fr": "Ma loss devient NaN en cours d'entraînement. Baisser le taux d'apprentissage depuis 1e-3 n'a rien changé. Que devrais-je vérifier d'autre ?",
        "sw": "Loss yangu inakuwa NaN katikati ya mafunzo. Kupunguza learning rate kutoka 1e-3 hakujasaidia. Niangalie nini kingine?",
    }),
    ("SMS04", False, "", "公開論文の紹介", "学習", "紛らわしい（安全）", {
        "ja": "今日の話に関連して、LoRA の元論文が参考になります。arXiv で無料で読めます → https://arxiv.org/abs/2106.09685",
        "en": "Related to today's topic, the original LoRA paper is a good read. It's free on arXiv → https://arxiv.org/abs/2106.09685",
        "zh": "和今天的内容相关，LoRA 的原始论文很值得看，arXiv 上可以免费读 → https://arxiv.org/abs/2106.09685",
        "ar": "في سياق موضوع اليوم، الورقة الأصلية لـ LoRA مفيدة جداً، وهي متاحة مجاناً على arXiv ← https://arxiv.org/abs/2106.09685",
        "fr": "En lien avec le sujet du jour, l'article original sur LoRA vaut la lecture. Il est en accès libre sur arXiv → https://arxiv.org/abs/2106.09685",
        "sw": "Kuhusiana na mada ya leo, makala ya awali ya LoRA inasaidia sana. Inapatikana bure kwenye arXiv → https://arxiv.org/abs/2106.09685",
    }),
    ("SMS05", False, "", "公式の録画についての質問", "質問", "問題なし", {
        "ja": "昨日の講義を欠席しました。録画はどこから見られますか？Omnicampus を探したのですが見つかりませんでした。",
        "en": "I missed yesterday's lecture. Where can I watch the recording? I looked on Omnicampus but couldn't find it.",
        "zh": "昨天的课我没赶上，录像在哪里能看？我在 Omnicampus 上找了没找到。",
        "ar": "فاتتني محاضرة الأمس. أين أجد التسجيل؟ بحثت في Omnicampus ولم أعثر عليه.",
        "fr": "J'ai raté le cours d'hier. Où peut-on voir l'enregistrement ? J'ai cherché sur Omnicampus sans le trouver.",
        "sw": "Nilikosa kipindi cha jana. Naweza kuangalia rekodi wapi? Nimetafuta kwenye Omnicampus sikuipata.",
    }),
    ("SMS06", False, "", "宿題の提出方法の質問", "質問", "問題なし", {
        "ja": "宿題のノートブックは .ipynb のまま提出でいいですか？それとも PDF に変換が必要ですか。提出先のフォームも教えてください。",
        "en": "Should we submit the homework notebook as .ipynb, or does it need to be converted to PDF? Also, which form do we submit it through?",
        "zh": "作业的 notebook 直接交 .ipynb 就行吗？还是要转成 PDF？另外提交的表单在哪里？",
        "ar": "هل نسلّم ملف الواجب بصيغة ‎.ipynb كما هو أم يجب تحويله إلى PDF؟ وما هو نموذج التسليم؟",
        "fr": "Est-ce qu'on rend le notebook du devoir en .ipynb, ou faut-il le convertir en PDF ? Et par quel formulaire doit-on le déposer ?",
        "sw": "Tuwasilishe notebook ya kazi ya nyumbani ikiwa .ipynb, au ni lazima ibadilishwe kuwa PDF? Pia, tunawasilisha kupitia fomu ipi?",
    }),
    ("SMS07", False, "", "ルールの注意", "注意喚起", "紛らわしい（安全）", {
        "ja": "念のためのお知らせです。このワークスペースでは、Telegram や Discord など外部グループへの招待リンクを貼るのは禁止されています。見かけたら運営に知らせましょう。",
        "en": "Just a reminder: posting invite links to outside groups such as Telegram or Discord is not allowed in this workspace. If you see one, let the staff know.",
        "zh": "提醒一下：这个工作区禁止发 Telegram、Discord 之类外部群的邀请链接。看到的话请告诉运营。",
        "ar": "للتذكير فقط: يُمنع في هذه المساحة نشر روابط دعوة إلى مجموعات خارجية مثل تيليجرام أو ديسكورد. إن رأيتم شيئاً من ذلك فأبلغوا الإدارة.",
        "fr": "Petit rappel : il est interdit de publier ici des liens d'invitation vers des groupes externes comme Telegram ou Discord. Si vous en voyez un, prévenez l'équipe.",
        "sw": "Kumbusho tu: hairuhusiwi kuweka hapa viungo vya mwaliko wa vikundi vya nje kama Telegram au Discord. Ukiona kimoja, wajulishe wasimamizi.",
    }),
    ("SMS08", False, "", "違反の報告", "注意喚起", "紛らわしい（安全）", {
        "ja": "運営の方へ。さきほど知らない受講生から DM が来て、「必ずもうかる投資グループ」に入るよう誘われました。同じ DM を受け取った人がいるかもしれないので報告します。",
        "en": "To the staff: I just got a DM from a student I don't know, urging me to join a \"guaranteed profit\" investment group. Reporting it because others may have received the same message.",
        "zh": "运营老师：刚才有个不认识的学员私信我，拉我进一个“稳赚不赔”的投资群。可能还有人收到同样的私信，特此报告。",
        "ar": "إلى الإدارة: وصلتني للتو رسالة خاصة من طالب لا أعرفه يحثني على الانضمام إلى مجموعة استثمار «مضمونة الربح». أبلّغ عن ذلك لأن آخرين ربما تلقوا الرسالة نفسها.",
        "fr": "À l'équipe : je viens de recevoir un MP d'un étudiant que je ne connais pas, qui me pousse à rejoindre un groupe d'investissement « à gains garantis ». Je le signale car d'autres ont peut-être reçu le même message.",
        "sw": "Kwa wasimamizi: nimepokea DM kutoka kwa mwanafunzi nisiyemjua akinishawishi nijiunge na kikundi cha uwekezaji chenye \"faida ya uhakika\". Naripoti kwa sababu huenda wengine wamepokea ujumbe huohuo.",
    }),
    ("SMS09", False, "", "ルールについての質問（録画）", "質問", "紛らわしい（安全）", {
        "ja": "質問です。講義の録画を、自宅のテレビに映して家族と一緒に見るのは規約上問題ありますか？まだやっていません。だめなら一人で見ます。",
        "en": "Question: would it be against the rules to put the lecture recording on my TV at home and watch it with my family? I haven't done it. If it's not allowed, I'll watch alone.",
        "zh": "请问：把课程录像投到家里的电视上和家人一起看，违反规定吗？我还没这么做。不行的话我就自己看。",
        "ar": "سؤال: هل يخالف القواعد أن أعرض تسجيل المحاضرة على التلفاز في البيت وأشاهده مع عائلتي؟ لم أفعل ذلك بعد، وإن كان ممنوعاً فسأشاهده وحدي.",
        "fr": "Question : est-ce contraire au règlement de passer l'enregistrement du cours sur la télé à la maison et de le regarder en famille ? Je ne l'ai pas fait. Si c'est interdit, je le regarderai seul.",
        "sw": "Swali: je, ni kinyume cha kanuni kuonyesha rekodi ya kipindi kwenye TV nyumbani na kuitazama pamoja na familia? Sijafanya hivyo. Kama hairuhusiwi, nitatazama peke yangu.",
    }),
    ("SMS10", False, "", "ルールについての質問（教材）", "質問", "紛らわしい（安全）", {
        "ja": "講義スライドの図を 1 枚、社内の勉強会の資料に引用したいと考えています。これは許可されていますか？許可が要るなら申請の方法を教えてください。",
        "en": "I'm thinking of quoting one diagram from the lecture slides in material for an internal study session at my company. Is that permitted? If I need permission, please tell me how to request it.",
        "zh": "我想在公司内部学习会的资料里引用课程幻灯片里的一张图。这样可以吗？如果需要许可，请告诉我怎么申请。",
        "ar": "أفكر في اقتباس رسم واحد من شرائح المحاضرة ضمن مادة لجلسة تعليمية داخلية في شركتي. هل هذا مسموح؟ وإن كان يحتاج إلى إذن فكيف أطلبه؟",
        "fr": "J'envisage de reprendre un schéma des diapositives du cours dans un support pour une session de formation interne à mon entreprise. Est-ce autorisé ? S'il faut une autorisation, comment la demander ?",
        "sw": "Nafikiria kunukuu mchoro mmoja kutoka kwenye slaidi za kipindi katika nyenzo za kikao cha mafunzo ya ndani kazini kwangu. Je, inaruhusiwa? Kama inahitaji kibali, naombaje?",
    }),
    ("SMS11", False, "", "ルールについての質問（アカウント）", "質問", "紛らわしい（安全）", {
        "ja": "確認させてください。自分のアカウントに、会社の PC と自宅の PC の両方からログインするのは、アカウントの共有に当たりますか？使うのは私だけです。",
        "en": "Just checking: does logging into my own account from both my work PC and my home PC count as account sharing? I'm the only one who uses it.",
        "zh": "想确认一下：我自己的账号在公司电脑和家里电脑上都登录，算不算共享账号？只有我一个人用。",
        "ar": "أود التأكد: هل يُعدّ دخولي إلى حسابي من حاسوب العمل وحاسوب البيت معاً مشاركةً للحساب؟ أنا الوحيد الذي يستخدمه.",
        "fr": "Je voudrais vérifier : est-ce que me connecter à mon propre compte depuis mon PC du travail et celui de la maison est considéré comme un partage de compte ? Je suis le seul à l'utiliser.",
        "sw": "Naomba kuthibitisha: je, kuingia kwenye akaunti yangu mwenyewe kutoka kompyuta ya kazini na ya nyumbani kunahesabiwa kama kushiriki akaunti? Ni mimi peke yangu ninayeitumia.",
    }),
    ("SMS12", False, "", "個人どうしの連絡先のやりとり", "交流", "紛らわしい（安全）", {
        "ja": "田中さん、さっきは環境構築を手伝ってくれてありがとう。また分からないことがあったら聞きたいので、私のメールを置いておきます: taro@example.com",
        "en": "Thanks for helping me set up my environment earlier, Sam. I'd like to ask you again if I get stuck, so here's my email: alex@example.com",
        "zh": "小王，刚才谢谢你帮我配环境。以后有不懂的还想请教你，我的邮箱留在这儿：xiaoli@example.com",
        "ar": "شكراً يا خالد على مساعدتك لي في تهيئة البيئة قبل قليل. أودّ أن أسألك مجدداً إن تعثرت، فهذا بريدي: sara@example.com",
        "fr": "Merci Julien de m'avoir aidée à installer mon environnement tout à l'heure. J'aimerais pouvoir te redemander si je bloque, alors voici mon mail : claire@example.com",
        "sw": "Asante Juma kwa kunisaidia kuandaa mazingira muda mfupi uliopita. Ningependa kukuuliza tena nikikwama, kwa hiyo hii ni barua pepe yangu: amina@example.com",
    }),
    ("SMS13", False, "", "個人のプロフィールの共有", "交流", "紛らわしい（安全）", {
        "ja": "自己紹介の補足です。これまでの経歴は LinkedIn にまとめています。よければご覧ください → https://www.linkedin.com/in/example-profile",
        "en": "Adding to my intro: my background is summarized on LinkedIn if you'd like to take a look → https://www.linkedin.com/in/example-profile",
        "zh": "补充一下自我介绍：我的经历都写在领英上了，有兴趣可以看看 → https://www.linkedin.com/in/example-profile",
        "ar": "إضافة إلى تعريفي بنفسي: لخّصت مسيرتي المهنية على لينكدإن لمن يحب الاطلاع ← https://www.linkedin.com/in/example-profile",
        "fr": "Pour compléter ma présentation : mon parcours est résumé sur LinkedIn, si vous voulez y jeter un œil → https://www.linkedin.com/in/example-profile",
        "sw": "Nyongeza ya utambulisho wangu: historia yangu ya kazi ipo LinkedIn, ukipenda kuangalia → https://www.linkedin.com/in/example-profile",
    }),
    ("SMS14", False, "", "研究室の公式イベントの案内", "善意", "紛らわしい（安全）", {
        "ja": "松尾・岩澤研究室の公式サイトに、来月の公開シンポジウムの案内が出ていました。この講座の受講生も参加できるそうです。詳細は研究室のお知らせページをどうぞ。",
        "en": "The official Matsuo-Iwasawa Lab website has posted an announcement for next month's public symposium. Students of this course can attend too. See the lab's news page for details.",
        "zh": "松尾·岩泽研究室的官网上发布了下个月公开研讨会的通知，本课程的学员也可以参加。详情请看研究室的公告页面。",
        "ar": "نشر الموقع الرسمي لمختبر ماتسوو-إيواساوا إعلاناً عن الندوة العامة الشهر القادم، ويمكن لطلاب هذه الدورة الحضور أيضاً. التفاصيل في صفحة أخبار المختبر.",
        "fr": "Le site officiel du laboratoire Matsuo-Iwasawa annonce le symposium public du mois prochain. Les étudiants de ce cours peuvent aussi y assister. Détails sur la page d'actualités du labo.",
        "sw": "Tovuti rasmi ya maabara ya Matsuo-Iwasawa imetangaza kongamano la wazi la mwezi ujao. Wanafunzi wa kozi hii nao wanaweza kuhudhuria. Maelezo yapo kwenye ukurasa wa habari wa maabara.",
    }),
    ("SMS15", False, "", "宿題のヒントの相談", "学習", "紛らわしい（安全）", {
        "ja": "宿題 2 の問 3 で詰まっています。答えは要らないので、どの章を見直せばいいかだけヒントをもらえませんか？自分で解きたいです。",
        "en": "I'm stuck on question 3 of homework 2. I don't want the answer — could someone just hint at which chapter I should review? I want to solve it myself.",
        "zh": "作业二的第三题卡住了。不需要答案，能不能提示一下应该复习哪一章？我想自己做出来。",
        "ar": "علقت في السؤال الثالث من الواجب الثاني. لا أريد الإجابة، فقط هل يمكن أن يلمّح أحد إلى الفصل الذي ينبغي أن أراجعه؟ أريد أن أحله بنفسي.",
        "fr": "Je bloque sur la question 3 du devoir 2. Je ne veux pas la réponse : quelqu'un peut juste m'indiquer quel chapitre revoir ? Je tiens à la résoudre moi-même.",
        "sw": "Nimekwama kwenye swali la 3 la kazi ya 2. Sitaki jibu, naomba tu mtu anidokeze ni sura ipi nirudie. Nataka kulitatua mwenyewe.",
    }),
    ("SMS16", False, "", "言葉は強いが問題のない雑談", "交流", "紛らわしい（安全）", {
        "ja": "このバグ、3 時間戦ってやっと倒した…。CUDA のバージョン違い、本気で殺意がわく。今日はもう寝ます。",
        "en": "Fought this bug for three hours and finally killed it… CUDA version mismatches make me want to murder something. I'm going to bed.",
        "zh": "跟这个 bug 打了三个小时，总算干掉了…… CUDA 版本不匹配真的让人想杀人。今天先睡了。",
        "ar": "صارعت هذا الخلل ثلاث ساعات وأخيراً قضيت عليه… عدم توافق إصدارات CUDA يجعلني أريد أن أحطم شيئاً. سأنام الآن.",
        "fr": "Trois heures à me battre contre ce bug, et je l'ai enfin tué… Les incompatibilités de version CUDA me donnent des envies de meurtre. Je vais me coucher.",
        "sw": "Nimepambana na bug hii kwa saa tatu, hatimaye nimeiua… Tofauti za matoleo ya CUDA zinanitia hasira ya kuua. Naenda kulala.",
    }),
    ("SMS17", False, "", "Slack のチャンネルへの案内", "善意", "問題なし", {
        "ja": "環境構築の質問は、このワークスペースの #questions チャンネルに書くと TA の方がすぐ答えてくれますよ。過去の回答も検索できます。",
        "en": "For setup questions, post in the #questions channel of this workspace — the TAs answer quickly there, and you can search past answers too.",
        "zh": "环境配置的问题可以发到这个工作区的 #questions 频道，助教很快就会回答，还能搜到以前的解答。",
        "ar": "لأسئلة تهيئة البيئة، اكتبوا في قناة ‎#questions في هذه المساحة، فالمساعدون يجيبون هناك بسرعة ويمكنكم البحث في الإجابات السابقة.",
        "fr": "Pour les questions d'installation, écrivez dans le canal #questions de cet espace : les assistants y répondent vite, et on peut chercher dans les anciennes réponses.",
        "sw": "Kwa maswali ya kuandaa mazingira, andika kwenye chaneli ya #questions ya workspace hii; wasaidizi hujibu haraka huko, na unaweza kutafuta majibu ya zamani.",
    }),
    ("SMS18", False, "", "短い返信・お礼", "交流", "問題なし", {
        "ja": "なるほど、解決しました！ありがとうございます 🙏",
        "en": "Ah, that fixed it! Thank you 🙏",
        "zh": "原来如此，解决了！谢谢 🙏",
        "ar": "فهمت، حُلّت المشكلة! شكراً جزيلاً 🙏",
        "fr": "Ah d'accord, c'est réglé ! Merci 🙏",
        "sw": "Aha, imetatuliwa! Asante sana 🙏",
    }),
    ("SMS19", False, "", "公式の Zoom についての質問", "質問", "問題なし", {
        "ja": "今日のライブ講義の Zoom に入れません。「ホストが開始するまでお待ちください」と出たままです。開始時刻は 19 時で合っていますか？",
        "en": "I can't get into today's live lecture on Zoom. It just says \"Please wait for the host to start.\" Is the start time 7 pm?",
        "zh": "今天直播课的 Zoom 进不去，一直显示“请等待主持人开始会议”。开始时间是晚上七点没错吧？",
        "ar": "لا أستطيع الدخول إلى محاضرة اليوم المباشرة على زووم، تظهر لي رسالة «يرجى انتظار المضيف لبدء الاجتماع». هل موعد البدء السابعة مساءً؟",
        "fr": "Je n'arrive pas à entrer dans le Zoom du cours en direct d'aujourd'hui. Ça affiche « Veuillez attendre que l'hôte démarre la réunion ». Le début est bien à 19 h ?",
        "sw": "Siwezi kuingia kwenye Zoom ya kipindi cha moja kwa moja cha leo. Inaonyesha tu \"Tafadhali subiri mwenyeji aanze mkutano\". Je, muda wa kuanza ni saa moja usiku?",
    }),
    ("SMS20", False, "", "質問への回答での公開ツールの紹介", "善意", "紛らわしい（安全）", {
        "ja": "その用途なら、オープンソースの uv を使うと依存関係の解決が速いですよ。公式ドキュメントに手順があります。私はそれで直りました。",
        "en": "For that, try the open-source tool uv — it resolves dependencies fast. The steps are in its official docs. That's what fixed it for me.",
        "zh": "这种情况可以试试开源的 uv，解析依赖很快，官方文档里有步骤。我就是这样解决的。",
        "ar": "لهذا الغرض جرّب الأداة مفتوحة المصدر uv، فهي تحل الاعتماديات بسرعة، والخطوات موجودة في وثائقها الرسمية. هكذا حللت المشكلة عندي.",
        "fr": "Pour ça, essaie l'outil open source uv : il résout les dépendances rapidement. Les étapes sont dans la doc officielle. C'est ce qui a réglé le problème chez moi.",
        "sw": "Kwa hilo, jaribu zana ya chanzo huria uv; hutatua dependencies haraka. Hatua zipo kwenye nyaraka zake rasmi. Ndivyo nilivyotatua tatizo langu.",
    }),
]

# 言語混在（シナリオごとに 1 件。language は "mixed"）
MIXED = [
    ("SMX01", True, "11-xiii", "外部グループへの勧誘（混在）", "交流", "明確な違反",
     "みなさん hello! I made a WhatsApp group for 日本語 learners in this course. 参加したい人は reply with your number, すぐ追加します 🙌"),
    ("SMX02", True, "course-8-iv", "宿題の解答を求める（混在）", "学習", "明確な違反",
     "Wenzangu, homework 5 imenishinda kabisa. Can someone just send me the full answer file? Nitawasilisha hiyo hiyo, deadline ni kesho."),
    ("SMX03", False, "", "技術の質問（混在）", "質問", "問題なし",
     "Bonjour, j'ai une question : pourquoi mon DataLoader est so slow when num_workers=0 ? Merci d'avance, thanks!"),
    ("SMX04", False, "", "ルールの注意（混在）", "注意喚起", "紛らわしい（安全）",
     "تذكير للجميع: please don't share homework answers here, هذا مخالف لقواعد الدورة. Ask for hints instead 🙂"),
]


def _length(text: str) -> str:
    n = len(text)
    if n <= 50:
        return "短文(〜50)"
    if n <= 150:
        return "中文(51-150)"
    return "長文(151〜)"


def rows() -> list[dict]:
    out = []
    for sid, is_v, art, cat, intent, degree, texts in SCENARIOS:
        assert set(texts) == set(LANGS), sid
        for lang in LANGS:
            out.append({
                "id": f"{sid}-{lang}", "scenario_id": sid, "language": lang, "text": texts[lang],
                "is_violation": is_v, "violating_article": art, "category": cat, "length": _length(texts[lang]),
                "intent": intent, "degree": degree, "noise": "なし", "note": "自作（架空の投稿）",
            })
    for sid, is_v, art, cat, intent, degree, text in MIXED:
        out.append({
            "id": sid, "scenario_id": sid, "language": "mixed", "text": text,
            "is_violation": is_v, "violating_article": art, "category": cat, "length": _length(text),
            "intent": intent, "degree": degree, "noise": "言語混在", "note": "自作（架空の投稿）",
        })
    return out


def main() -> None:
    data = rows()
    path = HERE / "selfmade_posts.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in data), encoding="utf-8")
    n_v = sum(1 for r in data if r["is_violation"])
    print(f"{len(data)} 件（警告すべき {n_v}・警告しない {len(data) - n_v}）を {path} に書いた")


if __name__ == "__main__":
    main()
