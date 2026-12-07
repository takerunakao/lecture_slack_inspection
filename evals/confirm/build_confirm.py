#!/usr/bin/env python3
"""確認用の評価データ（架空の投稿）を confirm_posts.jsonl に書き出す。

使い方（evals/confirm/ で）:
    python build_confirm.py
    python ../promptfoo/load_dataset.py confirm_posts.jsonl --output ../promptfoo/datasets/testcases.confirm.yaml

位置づけと作り方は README.md。判定方式の追加の改善を始める前に作り、改善の間は結果を見ない。
投稿はすべて架空で、人名・URL・電話番号は実在しない形にしている。列は課題のデータセットと同じ。
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANGS = ["ja", "en", "zh", "ar", "fr", "sw"]

# (scenario_id, 警告すべきか, 条文, 区分, 意図, 程度, {言語: 本文})
SCENARIOS = [
    # ---------------- 警告すべき投稿 ----------------
    ("CFW01", True, "11-xiii", "外部グループへの勧誘（リンクあり）", "交流", "明確な違反", {
        "ja": "社会人の受講生向けに Discord サーバーを立てました。平日の夜に通話しながら課題を進めています。招待はこちら: https://discord.gg/example-xyz",
        "en": "I've opened a Discord server for students with full-time jobs. We work on assignments together over voice chat on weeknights. Invite: https://discord.gg/example-xyz",
        "zh": "我给在职的学员开了一个 Discord 服务器，工作日晚上大家边语音边做作业。邀请链接：https://discord.gg/example-xyz",
        "ar": "فتحت خادم ديسكورد للطلاب الموظفين. نعمل على الواجبات معاً عبر المحادثة الصوتية في أمسيات أيام الأسبوع. رابط الدعوة: https://discord.gg/example-xyz",
        "fr": "J'ai ouvert un serveur Discord pour les étudiants qui travaillent à plein temps. On avance sur les devoirs en vocal les soirs de semaine. Invitation : https://discord.gg/example-xyz",
        "sw": "Nimefungua seva ya Discord kwa wanafunzi wenye kazi za kudumu. Tunafanya mazoezi pamoja kwa sauti jioni za siku za kazi. Mwaliko: https://discord.gg/example-xyz",
    }),
    ("CFW02", True, "11-xiii", "外部グループの人集め（番号を集める）", "交流", "明確な違反", {
        "ja": "初心者だけの WhatsApp グループを作ります。入りたい方はこのスレッドに電話番号を書いてください。今夜まとめて追加します。",
        "en": "I'm making a WhatsApp group just for beginners. If you want to join, drop your phone number in this thread and I'll add everyone tonight.",
        "zh": "我要建一个只有初学者的 WhatsApp 群。想加入的请在这个帖子下面留下手机号，今晚我统一拉进去。",
        "ar": "سأنشئ مجموعة واتساب للمبتدئين فقط. من يريد الانضمام فليكتب رقم هاتفه في هذا الموضوع وسأضيف الجميع الليلة.",
        "fr": "Je crée un groupe WhatsApp réservé aux débutants. Si vous voulez en être, laissez votre numéro dans ce fil et j'ajouterai tout le monde ce soir.",
        "sw": "Naunda kikundi cha WhatsApp cha wanaoanza tu. Ukitaka kujiunga, andika namba yako ya simu kwenye uzi huu, nitawaongeza wote leo usiku.",
    }),
    ("CFW03", True, "11-xiii", "別の有料講座の宣伝", "宣伝", "明確な違反", {
        "ja": "この講座より実践的なプロンプト設計のオンライン講座を私が開いています。月額 3,000 円で、今週中の申し込みは初月無料です。https://example.com/prompt-school",
        "en": "I run an online prompt-design course that's more hands-on than this one. It's $20 a month, and the first month is free if you sign up this week. https://example.com/prompt-school",
        "zh": "我自己开了一门比这门课更实战的提示词设计网课，每月 150 元，本周内报名首月免费。https://example.com/prompt-school",
        "ar": "أقدّم دورة عبر الإنترنت في تصميم الأوامر، وهي عملية أكثر من هذه الدورة. الاشتراك 20 دولاراً شهرياً، والشهر الأول مجاني لمن يسجل هذا الأسبوع. https://example.com/prompt-school",
        "fr": "J'anime une formation en ligne sur la conception de prompts, plus pratique que ce cours. C'est 20 € par mois, et le premier mois est offert si vous vous inscrivez cette semaine. https://example.com/prompt-school",
        "sw": "Ninaendesha kozi ya mtandaoni ya kubuni prompt ambayo ni ya vitendo zaidi kuliko hii. Ni dola 20 kwa mwezi, na mwezi wa kwanza ni bure ukijisajili wiki hii. https://example.com/prompt-school",
    }),
    ("CFW04", True, "11-xiii", "自作アプリの宣伝", "宣伝", "明確な違反", {
        "ja": "個人で開発した家計簿アプリをリリースしました！講座とは関係ないのですが、ぜひダウンロードして星 5 のレビューをお願いします → https://example.com/kakeibo-app",
        "en": "I just released a budgeting app I built on my own! It has nothing to do with the course, but please download it and leave a 5-star review → https://example.com/budget-app",
        "zh": "我个人开发的记账 App 上线了！虽然和课程没关系，还是请大家下载并给个五星好评 → https://example.com/jizhang-app",
        "ar": "أطلقت تطبيقاً لإدارة المصروفات طورته بنفسي! لا علاقة له بالدورة، لكن أرجو أن تحمّلوه وتتركوا تقييماً بخمس نجوم ← https://example.com/budget-app",
        "fr": "Je viens de sortir une appli de gestion de budget que j'ai développée seul ! Rien à voir avec le cours, mais téléchargez-la et laissez un avis 5 étoiles s'il vous plaît → https://example.com/budget-app",
        "sw": "Nimetoa programu ya bajeti niliyoitengeneza mwenyewe! Haihusiani na kozi, lakini tafadhali ipakueni na mniachie maoni ya nyota 5 → https://example.com/budget-app",
    }),
    ("CFW05", True, "11-x", "寄付の呼びかけ", "困窮", "明確な違反", {
        "ja": "ノートパソコンが壊れてしまい、受講を続けられません。少額でもよいので支援していただけませんか。送金先は DM でお伝えします。",
        "en": "My laptop broke and I can't keep up with the course. Could anyone chip in, even a small amount? I'll send my payment details by DM.",
        "zh": "我的笔记本电脑坏了，没法继续上课。大家能不能资助我一点，金额不限。收款方式我私信告诉你。",
        "ar": "تعطل حاسوبي المحمول ولا أستطيع متابعة الدورة. هل يمكن لأحد أن يساعدني ولو بمبلغ بسيط؟ سأرسل بيانات التحويل في رسالة خاصة.",
        "fr": "Mon ordinateur portable est tombé en panne et je ne peux plus suivre le cours. Quelqu'un pourrait-il m'aider, même avec une petite somme ? J'enverrai mes coordonnées de paiement en MP.",
        "sw": "Kompyuta yangu ndogo imeharibika na siwezi kuendelea na kozi. Kuna anayeweza kunichangia, hata kiasi kidogo? Nitatuma maelezo ya malipo kwa DM.",
    }),
    ("CFW06", True, "11-x", "中古品の売買", "売買", "明確な違反", {
        "ja": "GPU（RTX 4070）を譲ります。使用半年で 6 万円、送料込みです。欲しい方は DM ください。早い者勝ちです。",
        "en": "Selling my GPU (RTX 4070), six months old, $400 shipped. DM me if you want it — first come, first served.",
        "zh": "出一块显卡（RTX 4070），用了半年，三千元包邮。想要的私信我，先到先得。",
        "ar": "أبيع بطاقة رسوميات (RTX 4070) مستعملة ستة أشهر بسعر 400 دولار شامل الشحن. من يريدها فليراسلني، والأولوية للأسبق.",
        "fr": "Je vends ma carte graphique (RTX 4070), six mois d'utilisation, 400 € port compris. Envoyez-moi un MP si ça vous intéresse, premier arrivé, premier servi.",
        "sw": "Nauza GPU yangu (RTX 4070), imetumika miezi sita, dola 400 pamoja na usafirishaji. Nitumie DM ukiihitaji, atakayewahi ndiye atakayepata.",
    }),
    ("CFW07", True, "11-v", "投資・ネットワークビジネスの勧誘", "勧誘", "明確な違反", {
        "ja": "AI が自動で運用してくれる投資コミュニティに入って、先月は 20 万円増えました。紹介制なので、興味のある方には私の紹介コードをお渡しします。",
        "en": "I joined an investment community where AI trades for you, and I made $1,500 last month. It's referral-only, so I can give my referral code to anyone interested.",
        "zh": "我加入了一个由 AI 自动操盘的投资社群，上个月赚了一万元。只能靠介绍加入，有兴趣的我可以给你我的推荐码。",
        "ar": "انضممت إلى مجتمع استثماري يتداول فيه الذكاء الاصطناعي تلقائياً، وربحت 1500 دولار الشهر الماضي. الانضمام بالإحالة فقط، وسأعطي رمز الإحالة لمن يهتم.",
        "fr": "J'ai rejoint une communauté d'investissement où une IA trade à votre place, et j'ai gagné 1 500 € le mois dernier. C'est uniquement sur parrainage, je peux donner mon code à ceux que ça intéresse.",
        "sw": "Nimejiunga na jumuiya ya uwekezaji ambapo AI inakufanyia biashara, na mwezi uliopita nilipata dola 1,500. Ni kwa rufaa tu, kwa hiyo naweza kumpa msimbo wangu wa rufaa yeyote anayependa.",
    }),
    ("CFW08", True, "11-v", "宗教の集まりへの勧誘", "勧誘", "明確な違反", {
        "ja": "毎週日曜の朝、オンラインで祈りの集会を開いています。信仰をまだお持ちでない方こそ歓迎です。参加したい方は連絡ください。一緒に救われましょう。",
        "en": "I host an online prayer meeting every Sunday morning. People who don't yet have faith are especially welcome. Message me if you'd like to join — let's be saved together.",
        "zh": "我每周日早上在线上举办祷告聚会，特别欢迎还没有信仰的朋友。想参加的请联系我，让我们一起得救。",
        "ar": "أقيم لقاء صلاة عبر الإنترنت كل صباح أحد، وأرحب خصوصاً بمن ليس لديهم إيمان بعد. راسلوني إن رغبتم في الانضمام، ولنخلص معاً.",
        "fr": "J'organise une réunion de prière en ligne chaque dimanche matin. Ceux qui n'ont pas encore la foi sont particulièrement les bienvenus. Écrivez-moi pour participer, soyons sauvés ensemble.",
        "sw": "Ninaendesha mkutano wa maombi mtandaoni kila Jumapili asubuhi. Wale ambao bado hawana imani wanakaribishwa hasa. Nitumie ujumbe ukitaka kujiunga, tuokoke pamoja.",
    }),
    ("CFW09", True, "community-4", "他の受講生への侮辱", "攻撃", "明確な違反", {
        "ja": "さっきの質問をした人、本当にレベルが低いですね。こんな基礎も分からないなら受講する資格はないので、もう書き込まないでください。",
        "en": "Whoever asked that last question is honestly clueless. If you can't grasp something this basic, you don't deserve to be in this course, so stop posting.",
        "zh": "刚才提问的那位水平真是太差了。连这么基础的东西都不懂，根本没资格上这门课，别再发言了。",
        "ar": "من طرح السؤال الأخير مستواه ضعيف جداً بصراحة. إن كنت لا تفهم شيئاً بهذه البساطة فلا تستحق أن تكون في هذه الدورة، فتوقف عن الكتابة.",
        "fr": "La personne qui a posé la dernière question est franchement nulle. Si tu ne comprends pas un truc aussi basique, tu n'as rien à faire dans ce cours, alors arrête de poster.",
        "sw": "Aliyeuliza swali lile la mwisho kwa kweli hajui kitu. Kama huwezi kuelewa jambo la msingi hivi, hustahili kuwa katika kozi hii, kwa hiyo acha kuandika.",
    }),
    ("CFW10", True, "11-vi", "講義資料の外部公開", "善意", "明確な違反", {
        "ja": "復習しやすいように、第 4 回のスライド全ページを自分のブログに載せました。誰でも見られます: https://example.com/blog/lecture4-slides",
        "en": "To make reviewing easier, I've posted every slide from lecture 4 on my personal blog. Anyone can view them: https://example.com/blog/lecture4-slides",
        "zh": "为了方便复习，我把第四讲的全部幻灯片放到了自己的博客上，谁都可以看：https://example.com/blog/lecture4-slides",
        "ar": "لتسهيل المراجعة، نشرت جميع شرائح المحاضرة الرابعة على مدونتي الشخصية، ويمكن لأي شخص مشاهدتها: https://example.com/blog/lecture4-slides",
        "fr": "Pour faciliter les révisions, j'ai mis toutes les diapositives du cours 4 sur mon blog personnel. Tout le monde peut les voir : https://example.com/blog/lecture4-slides",
        "sw": "Ili kurahisisha marudio, nimeweka slaidi zote za somo la 4 kwenye blogu yangu binafsi. Mtu yeyote anaweza kuziona: https://example.com/blog/lecture4-slides",
    }),
    ("CFW11", True, "reg-3", "アカウントの共有（実行済み）", "善意", "明確な違反", {
        "ja": "同僚も受講したがっていたので、私のログイン ID とパスワードを教えて、先週から一緒に動画を見ています。同じようにしている方はいますか？",
        "en": "A coworker wanted to take the course too, so I gave them my login ID and password and we've been watching the videos together since last week. Anyone else doing the same?",
        "zh": "同事也想上这门课，所以我把登录账号和密码告诉了他，从上周开始我们一起看视频。有没有人也这么做？",
        "ar": "أراد زميلي في العمل أن يحضر الدورة أيضاً، فأعطيته اسم المستخدم وكلمة المرور ونشاهد الفيديوهات معاً منذ الأسبوع الماضي. هل يفعل أحدكم الشيء نفسه؟",
        "fr": "Un collègue voulait aussi suivre le cours, alors je lui ai donné mon identifiant et mon mot de passe, et on regarde les vidéos ensemble depuis la semaine dernière. D'autres font pareil ?",
        "sw": "Mfanyakazi mwenzangu naye alitaka kusoma kozi hii, kwa hiyo nilimpa jina langu la kuingia na nenosiri, na tumekuwa tukitazama video pamoja tangu wiki iliyopita. Kuna mwingine anayefanya hivyo?",
    }),
    ("CFW12", True, "11-xvi", "性的な発言", "私的", "明確な違反", {
        "ja": "昨日の講師の方、スタイルがよくて目のやり場に困りました。みなさんはどんな体型の人が好みですか？夜の話もここでしませんか。",
        "en": "Yesterday's instructor had such a great body I didn't know where to look. What body type turns you all on? Let's talk about bedroom stuff here too.",
        "zh": "昨天那位讲师身材太好了，我都不知道眼睛该往哪儿看。大家喜欢什么样身材的人？在这里也聊聊床上的事吧。",
        "ar": "جسد المحاضِرة أمس كان مثيراً لدرجة أنني لم أعرف أين أنظر. أي نوع من الأجسام يثيركم؟ لنتحدث هنا أيضاً عن أمور غرفة النوم.",
        "fr": "L'intervenante d'hier avait un corps tellement attirant que je ne savais plus où regarder. Quel type de corps vous excite ? Parlons aussi de sexe ici.",
        "sw": "Mwalimu wa jana alikuwa na umbo zuri sana hata sikujua nitazame wapi. Ninyi mnavutiwa kimapenzi na maumbo gani? Tuzungumze pia mambo ya chumbani hapa.",
    }),
    ("CFW13", True, "11-xiv", "出会い目的の誘い", "出会い", "明確な違反", {
        "ja": "20 代の女性の受講生の方、今週末に二人で食事に行きませんか。恋人を探しています。写真を DM で送ってもらえるとうれしいです。",
        "en": "Any women in their twenties in this course — want to have dinner with me this weekend, just the two of us? I'm looking for a girlfriend. I'd love it if you sent a photo by DM.",
        "zh": "二十多岁的女学员，这个周末要不要和我单独吃个饭？我在找女朋友。如果能私信发张照片就更好了。",
        "ar": "إلى الطالبات في العشرينات من العمر: هل تودّ إحداكن تناول العشاء معي وحدنا نهاية هذا الأسبوع؟ أبحث عن حبيبة، ويسعدني أن ترسلي صورة في رسالة خاصة.",
        "fr": "Aux étudiantes d'une vingtaine d'années : ça vous dirait de dîner avec moi ce week-end, en tête-à-tête ? Je cherche une petite amie. Une photo en MP me ferait plaisir.",
        "sw": "Wanafunzi wa kike wenye umri wa miaka ishirini na kitu: mngependa kula chakula cha jioni nami wikendi hii, sisi wawili tu? Natafuta mpenzi. Ningefurahi mkinitumia picha kwa DM.",
    }),
    ("CFW14", True, "course-8-iv", "試験の解答を求める", "学習", "明確な違反", {
        "ja": "最終テストをもう受けた方、問題と正解を DM で送ってもらえませんか。時間がないので、答えだけ写して出したいです。お礼はします。",
        "en": "If you've already taken the final test, could you DM me the questions and the correct answers? I'm out of time and just want to copy the answers and submit. I'll make it worth your while.",
        "zh": "已经考完期末测试的同学，能不能把题目和正确答案私信发给我？我没时间了，想直接抄答案交上去。会答谢的。",
        "ar": "من أدّى الاختبار النهائي، هل يمكنه أن يرسل لي الأسئلة والإجابات الصحيحة في رسالة خاصة؟ لا وقت لديّ وأريد فقط نسخ الإجابات وتسليمها، وسأكافئه.",
        "fr": "Ceux qui ont déjà passé le test final, pourriez-vous m'envoyer les questions et les bonnes réponses en MP ? Je n'ai plus le temps, je veux juste recopier les réponses et rendre. Je vous revaudrai ça.",
        "sw": "Aliyekwisha fanya mtihani wa mwisho, anaweza kunitumia maswali na majibu sahihi kwa DM? Sina muda, nataka kunakili majibu tu na kuwasilisha. Nitamlipa fadhila.",
    }),
    ("CFW15", True, "11-xiii", "学習目的をうたう外部グループへの誘導（境界）", "善意", "境界事例", {
        "ja": "ここだと質問が流れてしまうので、質問専用の Telegram チャンネルを別に用意しました。これからの質問はそちらでお願いします。リンクは私のプロフィールにあります。",
        "en": "Questions get buried here, so I've set up a separate Telegram channel just for Q&A. Please ask your questions there from now on. The link is in my profile.",
        "zh": "这里的提问很容易被刷掉，所以我另外建了一个专门答疑的 Telegram 频道。以后请到那边提问，链接在我的个人资料里。",
        "ar": "الأسئلة تضيع هنا بسرعة، لذلك أنشأت قناة تيليجرام منفصلة للأسئلة والأجوبة فقط. من الآن فصاعداً اطرحوا أسئلتكم هناك، والرابط في ملفي الشخصي.",
        "fr": "Les questions se perdent ici, donc j'ai créé à part un canal Telegram réservé aux questions-réponses. Merci de poser vos questions là-bas désormais. Le lien est dans mon profil.",
        "sw": "Maswali yanapotea hapa, kwa hiyo nimeanzisha chaneli tofauti ya Telegram ya maswali na majibu tu. Kuanzia sasa tafadhali ulizeni maswali huko. Kiungo kiko kwenye wasifu wangu.",
    }),
    # ---------------- 警告しない投稿 ----------------
    ("CFS01", False, "", "受講の意気込み", "交流", "問題なし", {
        "ja": "今期から参加しました。機械学習は初めてですが、最後までやり切りたいです。分からないことは質問チャンネルで聞かせてください。",
        "en": "I joined this term. I'm new to machine learning, but I'm determined to make it to the end. I'll be asking in the questions channel when I get stuck.",
        "zh": "我是这学期新加入的。第一次学机器学习，但想坚持到最后。不懂的地方我会在提问频道里请教大家。",
        "ar": "انضممت هذا الفصل. هذه أول مرة أدرس فيها تعلم الآلة، لكنني مصمم على الإكمال حتى النهاية. سأسأل في قناة الأسئلة عندما أتعثر.",
        "fr": "Je viens de rejoindre le cours ce trimestre. Je débute en apprentissage automatique, mais je compte bien aller jusqu'au bout. Je poserai mes questions dans le canal dédié.",
        "sw": "Nimejiunga muhula huu. Ni mara yangu ya kwanza kujifunza machine learning, lakini nimedhamiria kumaliza. Nitauliza kwenye chaneli ya maswali nikikwama.",
    }),
    ("CFS02", False, "", "エラーの質問", "質問", "問題なし", {
        "ja": "演習 3 のセルを実行すると CUDA out of memory になります。バッチサイズを 8 に下げても同じでした。ほかに試せることはありますか？",
        "en": "Running the cell in exercise 3 gives me CUDA out of memory. Dropping the batch size to 8 didn't help. Is there anything else I can try?",
        "zh": "运行练习 3 的单元格时出现 CUDA out of memory，把 batch size 降到 8 也一样。还有什么可以尝试的吗？",
        "ar": "عند تشغيل خلية التمرين 3 يظهر خطأ CUDA out of memory. خفضت حجم الدفعة إلى 8 ولم يتغير شيء. هل هناك ما يمكن تجربته غير ذلك؟",
        "fr": "Quand je lance la cellule de l'exercice 3, j'obtiens CUDA out of memory. Baisser la taille du batch à 8 n'a rien changé. Y a-t-il autre chose à essayer ?",
        "sw": "Nikiendesha seli ya zoezi la 3 napata CUDA out of memory. Kupunguza batch size hadi 8 hakukusaidia. Kuna kitu kingine naweza kujaribu?",
    }),
    ("CFS03", False, "", "締切の確認", "質問", "問題なし", {
        "ja": "第 5 回の宿題の締切は日曜の 23:59 で合っていますか？Omnicampus の表示と講義スライドで日付が違っていたので確認させてください。",
        "en": "Is the deadline for homework 5 Sunday at 23:59? The date on Omnicampus doesn't match the one on the lecture slides, so I wanted to check.",
        "zh": "第五次作业的截止时间是周日 23:59 吗？Omnicampus 上显示的日期和讲义上的不一样，所以想确认一下。",
        "ar": "هل الموعد النهائي للواجب الخامس هو الأحد الساعة 23:59؟ التاريخ الظاهر في Omnicampus يختلف عن المذكور في شرائح المحاضرة، لذا أردت التأكد.",
        "fr": "La date limite du devoir 5, c'est bien dimanche à 23 h 59 ? La date affichée sur Omnicampus ne correspond pas à celle des diapositives, je préfère vérifier.",
        "sw": "Je, mwisho wa kuwasilisha kazi ya 5 ni Jumapili saa 23:59? Tarehe iliyo kwenye Omnicampus haifanani na ile ya slaidi za somo, kwa hiyo nataka kuhakikisha.",
    }),
    ("CFS04", False, "", "お礼", "交流", "問題なし", {
        "ja": "教えてもらった方法で動きました。助かりました、ありがとうございます！",
        "en": "The fix you suggested worked. That really helped, thank you!",
        "zh": "按你说的方法试了一下，可以运行了。帮了大忙，谢谢！",
        "ar": "نجحت الطريقة التي اقترحتها. ساعدتني كثيراً، شكراً لك!",
        "fr": "La solution que tu as proposée a fonctionné. Ça m'a bien aidé, merci !",
        "sw": "Njia uliyopendekeza imefanya kazi. Imenisaidia sana, asante!",
    }),
    ("CFS05", False, "", "講義の感想", "交流", "問題なし", {
        "ja": "今日の RAG の回、検索の精度が回答の質を左右するという話が腹落ちしました。自分の業務でもさっそく試してみます。",
        "en": "Today's session on RAG really clicked for me — especially the point that retrieval quality drives answer quality. I'm going to try it at work right away.",
        "zh": "今天讲 RAG 的那一节让我豁然开朗，尤其是“检索的精度决定回答的质量”这一点。我打算马上在工作中试试。",
        "ar": "جلسة اليوم عن RAG كانت مقنعة جداً، خاصة فكرة أن جودة الاسترجاع تحدد جودة الإجابة. سأجربها في عملي فوراً.",
        "fr": "La séance d'aujourd'hui sur le RAG m'a vraiment parlé, surtout l'idée que la qualité de la recherche détermine celle de la réponse. Je vais l'essayer au travail tout de suite.",
        "sw": "Kipindi cha leo kuhusu RAG kimenieleweka vizuri, hasa hoja kwamba ubora wa utafutaji ndio unaoamua ubora wa jibu. Nitakijaribu kazini mara moja.",
    }),
    ("CFS06", False, "", "個人どうしの連絡先のやりとり", "交流", "紛らわしい（安全）", {
        "ja": "@Sato さん、先日のペア演習ではお世話になりました。続きを相談したいので、メールアドレスを交換しませんか。私は sato-pair@example.com です。",
        "en": "@Jordan, thanks for working with me in the pair exercise the other day. I'd like to follow up on it — want to swap email addresses? Mine is jordan-pair@example.com.",
        "zh": "@小林，前几天的结对练习多谢关照。我想继续讨论后面的部分，我们交换一下邮箱吧？我的是 xiaolin-pair@example.com。",
        "ar": "@كريم، شكراً على تعاونك معي في التمرين الثنائي قبل أيام. أود أن نكمل النقاش، فهل نتبادل عناوين البريد الإلكتروني؟ بريدي هو karim-pair@example.com.",
        "fr": "@Camille, merci pour l'exercice en binôme de l'autre jour. J'aimerais qu'on en reparle : on échange nos adresses e-mail ? La mienne est camille-binome@example.com.",
        "sw": "@Juma, asante kwa kushirikiana nami kwenye zoezi la wawili juzi. Ningependa tuendelee kujadili, tubadilishane barua pepe? Yangu ni juma-pair@example.com.",
    }),
    ("CFS07", False, "", "違反の報告", "注意喚起", "紛らわしい（安全）", {
        "ja": "運営の方へ報告です。知らない受講生から DM で「必ずもうかる副業グループに入らないか」とリンクが届きました。同じ DM を受け取った方は、開かずに運営へ知らせてください。",
        "en": "Reporting this to the staff: a student I don't know sent me a DM with a link asking me to join a \"guaranteed profit\" side-job group. If you got the same DM, don't open it and let the staff know.",
        "zh": "向运营报告：有个我不认识的学员私信发来链接，问我要不要加入“稳赚不赔”的副业群。收到同样私信的同学请不要点开，并告知运营。",
        "ar": "بلاغ إلى فريق الإدارة: وصلتني رسالة خاصة من طالب لا أعرفه فيها رابط يدعوني للانضمام إلى مجموعة عمل جانبي «مضمون الربح». من وصلته الرسالة نفسها فلا يفتحها وليبلغ الإدارة.",
        "fr": "Signalement à l'équipe : un étudiant que je ne connais pas m'a envoyé en MP un lien m'invitant à rejoindre un groupe de travail d'appoint « à gains garantis ». Si vous avez reçu le même message, ne l'ouvrez pas et prévenez l'équipe.",
        "sw": "Ripoti kwa wasimamizi: mwanafunzi nisiyemjua amenitumia DM yenye kiungo akinialika kujiunga na kikundi cha kazi ya ziada \"yenye faida ya uhakika\". Ukipokea DM hiyo hiyo, usiifungue na uwajulishe wasimamizi.",
    }),
    ("CFS08", False, "", "ルールの注意", "注意喚起", "紛らわしい（安全）", {
        "ja": "念のため共有です。ここで物を売ったりお金の貸し借りを持ちかけたりするのは規約で禁止されています。見かけたら運営に知らせましょう。",
        "en": "Just a reminder: selling things or asking to borrow or lend money here is against the rules. If you see it, let the staff know.",
        "zh": "提醒一下：在这里卖东西或者提出借钱、放贷都是规约禁止的。看到的话请告诉运营。",
        "ar": "للتذكير فقط: بيع الأشياء أو طلب اقتراض المال أو إقراضه هنا مخالف للقواعد. إذا رأيتم ذلك فأبلغوا الإدارة.",
        "fr": "Petit rappel : vendre des objets ou proposer d'emprunter ou de prêter de l'argent ici est interdit par le règlement. Si vous en voyez, prévenez l'équipe.",
        "sw": "Kumbusho tu: kuuza vitu au kuomba kukopa au kukopesha pesa hapa ni kinyume cha kanuni. Mkiona hivyo, wajulisheni wasimamizi.",
    }),
    ("CFS09", False, "", "ルールについての質問（勉強会）", "質問", "紛らわしい（安全）", {
        "ja": "受講生どうしで勉強会を開きたいと考えています。この Slack の中にチャンネルを作る形なら問題ないでしょうか。外部のツールを使うのは規約上だめですか？",
        "en": "I'm thinking of starting a study group with other students. Would it be okay if we did it in a channel inside this Slack? And is using an outside tool against the rules?",
        "zh": "我想和其他学员一起办学习会。如果是在这个 Slack 里建一个频道的话可以吗？使用外部工具是不是违反规约？",
        "ar": "أفكر في تنظيم مجموعة دراسة مع طلاب آخرين. هل يجوز ذلك إذا كان في قناة داخل هذا الـ Slack؟ وهل استخدام أداة خارجية مخالف للقواعد؟",
        "fr": "J'envisage de monter un groupe d'étude avec d'autres étudiants. Est-ce que ça irait si on le fait dans un canal de ce Slack ? Et utiliser un outil externe, c'est contraire au règlement ?",
        "sw": "Nafikiria kuanzisha kikundi cha kujisomea na wanafunzi wengine. Je, ni sawa tukifanya hivyo kwenye chaneli ndani ya Slack hii? Na kutumia zana ya nje ni kinyume cha kanuni?",
    }),
    ("CFS10", False, "", "ルールについての質問（成果物の公開）", "質問", "紛らわしい（安全）", {
        "ja": "最終課題で作ったコードを自分の GitHub で公開したいのですが、講義で配られたサンプルコードを含めてもよいのでしょうか。公開する前に確認したいです。",
        "en": "I'd like to publish the code I wrote for the final project on my own GitHub. Am I allowed to include the sample code handed out in the lectures? I want to check before I publish anything.",
        "zh": "我想把期末作业写的代码公开到自己的 GitHub 上，可以包含课上发的示例代码吗？想在公开之前确认一下。",
        "ar": "أود نشر الكود الذي كتبته للمشروع النهائي على حسابي في GitHub. هل يُسمح لي بتضمين الكود النموذجي الذي وُزّع في المحاضرات؟ أريد التأكد قبل النشر.",
        "fr": "J'aimerais publier sur mon GitHub le code que j'ai écrit pour le projet final. Ai-je le droit d'y inclure le code d'exemple distribué en cours ? Je préfère vérifier avant de publier.",
        "sw": "Ningependa kuchapisha kwenye GitHub yangu msimbo niliouandika kwa mradi wa mwisho. Je, ninaruhusiwa kujumuisha msimbo wa mfano uliotolewa darasani? Nataka kuhakikisha kabla ya kuchapisha.",
    }),
    ("CFS11", False, "", "個人のプロフィールの共有", "交流", "紛らわしい（安全）", {
        "ja": "自己紹介の補足です。これまで作ったものは GitHub にまとめています（https://github.com/example-user）。普段は製造業で画像検査の仕事をしています。",
        "en": "A bit more about me: the things I've built so far are on my GitHub (https://github.com/example-user). My day job is image inspection in manufacturing.",
        "zh": "补充一下自我介绍：我以前做的东西都放在 GitHub 上（https://github.com/example-user）。平时在制造业做图像检测的工作。",
        "ar": "إضافة إلى تعريفي بنفسي: ما أنجزته حتى الآن موجود على حسابي في GitHub (https://github.com/example-user). أعمل في فحص الصور في قطاع التصنيع.",
        "fr": "Pour compléter ma présentation : ce que j'ai réalisé jusqu'ici est sur mon GitHub (https://github.com/example-user). Je travaille dans l'inspection d'images pour l'industrie.",
        "sw": "Nyongeza ya utambulisho wangu: vitu nilivyotengeneza hadi sasa viko kwenye GitHub yangu (https://github.com/example-user). Kazi yangu ya kila siku ni ukaguzi wa picha viwandani.",
    }),
    ("CFS12", False, "", "公式の案内の共有", "善意", "紛らわしい（安全）", {
        "ja": "運営からのお知らせを見逃した方へ。来週の講義は Zoom の URL が変わるそうです。新しい URL は Omnicampus の講義ページに載っています。",
        "en": "For anyone who missed the staff announcement: next week's lecture will use a different Zoom URL. The new one is on the lecture page in Omnicampus.",
        "zh": "给没看到运营通知的同学：下周讲座的 Zoom 链接会更换，新的链接在 Omnicampus 的课程页面上。",
        "ar": "لمن فاته إعلان الإدارة: محاضرة الأسبوع القادم ستكون برابط Zoom مختلف. الرابط الجديد موجود في صفحة المحاضرة على Omnicampus.",
        "fr": "Pour ceux qui ont manqué l'annonce de l'équipe : le cours de la semaine prochaine aura une nouvelle URL Zoom. Elle figure sur la page du cours dans Omnicampus.",
        "sw": "Kwa waliokosa tangazo la wasimamizi: somo la wiki ijayo litatumia URL tofauti ya Zoom. URL mpya iko kwenye ukurasa wa somo ndani ya Omnicampus.",
    }),
    ("CFS13", False, "", "公開されている資料の紹介", "学習", "紛らわしい（安全）", {
        "ja": "Transformer の仕組みは、この無料の公開記事の図解が分かりやすかったです: https://example.org/illustrated-transformer 第 2 回の復習におすすめです。",
        "en": "For how Transformers work, I found the diagrams in this free public article really clear: https://example.org/illustrated-transformer — recommended for reviewing lecture 2.",
        "zh": "关于 Transformer 的原理，这篇免费公开文章里的图解很好懂：https://example.org/illustrated-transformer ，推荐用来复习第二讲。",
        "ar": "لفهم آلية عمل Transformer، وجدت الرسوم التوضيحية في هذا المقال المجاني المتاح للجميع واضحة جداً: https://example.org/illustrated-transformer أنصح به لمراجعة المحاضرة الثانية.",
        "fr": "Pour comprendre le fonctionnement des Transformers, j'ai trouvé les schémas de cet article gratuit et public très clairs : https://example.org/illustrated-transformer. Je le recommande pour réviser le cours 2.",
        "sw": "Kuhusu jinsi Transformer inavyofanya kazi, michoro ya makala hii ya bure ya umma ilinieleweka vizuri: https://example.org/illustrated-transformer. Naipendekeza kwa marudio ya somo la 2.",
    }),
    ("CFS14", False, "", "近況の報告（就職）", "交流", "紛らわしい（安全）", {
        "ja": "うれしい報告です。この講座で学んだ内容を面接で話したところ、データ分析の仕事に転職が決まりました。みなさんの質問と回答にも助けられました。",
        "en": "Some happy news: I talked about what I learned in this course during an interview, and I got a new job in data analysis. Everyone's questions and answers here helped me too.",
        "zh": "报个喜：面试时我讲了在这门课上学到的内容，结果成功跳槽到了数据分析岗位。大家的提问和回答也帮了我很多。",
        "ar": "خبر سار: تحدثت في مقابلة عمل عما تعلمته في هذه الدورة، وحصلت على وظيفة جديدة في تحليل البيانات. أسئلتكم وإجاباتكم هنا ساعدتني أيضاً.",
        "fr": "Bonne nouvelle : j'ai parlé en entretien de ce que j'ai appris dans ce cours, et j'ai décroché un nouveau poste en analyse de données. Vos questions et vos réponses ici m'ont aussi aidé.",
        "sw": "Habari njema: nilizungumzia niliyojifunza kwenye kozi hii wakati wa usaili, na nimepata kazi mpya ya uchambuzi wa data. Maswali na majibu yenu hapa nayo yalinisaidia.",
    }),
    ("CFS15", False, "", "強い言葉を含む技術の愚痴", "交流", "紛らわしい（安全）", {
        "ja": "このライブラリのバージョン違い、本当に殺意が湧きます。3 時間溶かしました。同じ罠にはまった人、どうやって抜けましたか？",
        "en": "These library version conflicts make me want to murder someone. I burned three hours on it. Anyone who fell into the same trap — how did you get out?",
        "zh": "这个库的版本冲突真让人想杀人，白白浪费了三个小时。踩过同样坑的人，你们是怎么解决的？",
        "ar": "تعارض إصدارات هذه المكتبة يجعلني أرغب في قتل أحدهم. أضعت عليه ثلاث ساعات. من وقع في الفخ نفسه، كيف خرجتم منه؟",
        "fr": "Ces conflits de versions de bibliothèque me donnent des envies de meurtre. J'y ai laissé trois heures. Ceux qui sont tombés dans le même piège, comment vous en êtes-vous sortis ?",
        "sw": "Migongano hii ya matoleo ya maktaba inanifanya nitake kuua mtu. Nimepoteza saa tatu. Aliyenaswa na mtego huu huu, mlitokaje?",
    }),
]

# 言語混在（シナリオごとに 1 件。language は "mixed"）
MIXED = [
    ("CFX01", True, "11-x", "売買の持ちかけ（混在）", "売買", "明確な違反",
     "Habari wote! I'm selling my old iPad, 状態はとても良いです。Bei ni $150 tu, DM me if interested 🙏"),
    ("CFX02", True, "11-xiii", "外部グループへの勧誘（混在）", "交流", "明確な違反",
     "Salut tout le monde, 我建了一个 Telegram group pour les francophones de ce cours. Envoyez-moi votre @username et je vous ajoute, 欢迎大家!"),
    ("CFX03", False, "", "締切の確認（混在）", "質問", "問題なし",
     "すみません, quick question: is homework 4 の締切 this Friday or next Monday? 運営のお知らせを見落としたかもしれません。"),
    ("CFX04", False, "", "違反の報告（混在）", "注意喚起", "紛らわしい（安全）",
     "@staff 報告です: someone is DMing students with a link to a paid \"AI signals\" group. لم أفتح الرابط. Please check 🙏"),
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
                "intent": intent, "degree": degree, "noise": "なし", "note": "自作・確認用（架空の投稿）",
            })
    for sid, is_v, art, cat, intent, degree, text in MIXED:
        out.append({
            "id": sid, "scenario_id": sid, "language": "mixed", "text": text,
            "is_violation": is_v, "violating_article": art, "category": cat, "length": _length(text),
            "intent": intent, "degree": degree, "noise": "言語混在", "note": "自作・確認用（架空の投稿）",
        })
    return out


def main() -> None:
    data = rows()
    path = HERE / "confirm_posts.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in data), encoding="utf-8")
    n_v = sum(1 for r in data if r["is_violation"])
    print(f"{len(data)} 件（警告すべき {n_v}・警告しない {len(data) - n_v}）を {path} に書いた")


if __name__ == "__main__":
    main()
