"""Génère catalogue.json et quiz.json (contenu pédagogique rédigé à la main pour le M2 SIE)."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1]
W, E, A = "https://fr.wikipedia.org/wiki/", "https://en.wikipedia.org/wiki/", "https://arxiv.org/abs/"
AR = lambda t: "https://ar.wikipedia.org/wiki/Special:Search?go=Go&search=" + t.replace(" ", "+")
THEMES = {"recsys": "Systèmes de recommandation", "ml": "Apprentissage automatique", "dl": "Apprentissage profond", "nlp": "Langue & LLM",
          "blockchain": "Blockchain", "la": "Learning analytics", "pedago": "Pédagogie numérique", "ethique": "Éthique & vie privée"}
# titre | description | langue | niveau 1-3 | durée (min) | type | url | mots-clés (normalisés en français pour rapprocher les langues)
C = {
"recsys": [
 ("Système de recommandation : vue d'ensemble", "Définitions, filtrage collaboratif, filtrage par contenu et approches hybrides.", "fr", 1, 15, "article", W+"Système_de_recommandation", "recommandation filtrage collaboratif contenu hybride introduction"),
 ("نظام التوصية", "مقدمة بالعربية حول أنظمة التوصية وأنواعها.", "ar", 1, 10, "article", AR("نظام التوصية"), "recommandation filtrage introduction hybride"),
 ("Recommendation Systems course (Google)", "Candidate generation, scoring and re-ranking, with exercises.", "en", 2, 60, "cours", "https://developers.google.com/machine-learning/recommendation", "recommandation candidats reranking embeddings cours"),
 ("Matrix factorization", "Latent factors, SVD-like models and implicit feedback.", "en", 2, 20, "article", E+"Matrix_factorization_(recommender_systems)", "recommandation factorisation matrice svd facteurs latents"),
 ("Neural Collaborative Filtering", "Remplacer le produit scalaire par un réseau de neurones : l'article fondateur de NCF.", "en", 3, 45, "article scientifique", A+"1708.05031", "recommandation ncf neurones embeddings implicite"),
 ("SASRec: Self-Attentive Sequential Recommendation", "Un Transformer causal pour prédire la prochaine interaction.", "en", 3, 45, "article scientifique", A+"1808.09781", "recommandation sequence transformer attention"),
 ("BERT4Rec", "Transformer bidirectionnel masqué pour la recommandation séquentielle.", "en", 3, 45, "article scientifique", A+"1904.06690", "recommandation sequence transformer bert masque"),
 ("Démarrage à froid (cold start)", "Pourquoi les nouveaux utilisateurs et items posent problème, et comment les traiter.", "en", 1, 10, "article", E+"Cold_start_(recommender_systems)", "recommandation demarrage froid nouveaux utilisateurs items")],
"ml": [
 ("Apprentissage automatique : les bases", "Supervisé, non supervisé, renforcement : panorama et vocabulaire.", "fr", 1, 20, "article", W+"Apprentissage_automatique", "apprentissage automatique supervise introduction"),
 ("تعلم الآلة", "مدخل بالعربية إلى تعلم الآلة وتطبيقاته.", "ar", 1, 15, "article", AR("تعلم الآلة"), "apprentissage automatique introduction supervise"),
 ("Machine Learning Crash Course (Google)", "Cours pratique : perte, descente de gradient, classification, généralisation.", "en", 1, 90, "cours", "https://developers.google.com/machine-learning/crash-course", "apprentissage automatique gradient classification cours"),
 ("Guide utilisateur scikit-learn", "Référence des algorithmes classiques en Python avec exemples.", "en", 2, 60, "documentation", "https://scikit-learn.org/stable/user_guide.html", "apprentissage automatique python scikit classification regression"),
 ("Validation croisée", "Estimer honnêtement la performance d'un modèle.", "fr", 2, 15, "article", W+"Validation_croisée", "apprentissage validation evaluation surapprentissage"),
 ("Surapprentissage", "Reconnaître et limiter le surajustement : régularisation, arrêt précoce.", "fr", 1, 10, "article", W+"Surapprentissage", "apprentissage surapprentissage regularisation evaluation"),
 ("Bandit manchot : exploration ou exploitation ?", "Epsilon-greedy, UCB, Thompson Sampling.", "en", 2, 25, "article", E+"Multi-armed_bandit", "apprentissage bandit exploration exploitation ab test"),
 ("Interpretable Machine Learning", "Livre libre de Christoph Molnar sur l'explicabilité.", "en", 3, 120, "livre", "https://christophm.github.io/interpretable-ml-book/", "apprentissage explicabilite shap interpretation")],
"dl": [
 ("Réseau de neurones artificiels", "Du perceptron aux réseaux multicouches.", "fr", 1, 20, "article", W+"Réseau_de_neurones_artificiels", "apprentissage profond neurones perceptron introduction"),
 ("تعلم عميق", "شرح مبسط لمفهوم التعلم العميق.", "ar", 1, 15, "article", AR("تعلم عميق"), "apprentissage profond neurones introduction"),
 ("Neural networks (3Blue1Brown)", "Comprendre visuellement la rétropropagation du gradient.", "en", 1, 60, "vidéo", "https://www.3blue1brown.com/topics/neural-networks", "apprentissage profond neurones retropropagation gradient visuel"),
 ("Dive into Deep Learning", "Livre interactif avec code PyTorch.", "en", 2, 180, "livre", "https://d2l.ai", "apprentissage profond pytorch python cours"),
 ("Tutoriels officiels PyTorch", "Tenseurs, autograd, entraînement de bout en bout.", "en", 2, 60, "documentation", "https://pytorch.org/tutorials/", "apprentissage profond pytorch python entrainement"),
 ("Attention Is All You Need", "L'article fondateur des Transformers.", "en", 3, 60, "article scientifique", A+"1706.03762", "transformer attention sequence apprentissage profond"),
 ("Adam: a method for stochastic optimization", "Comprendre l'optimiseur le plus utilisé.", "en", 3, 40, "article scientifique", A+"1412.6980", "apprentissage profond optimisation gradient adam"),
 ("Practical Deep Learning (fast.ai)", "Un cours orienté projets, du code à la mise en ligne.", "en", 2, 120, "cours", "https://course.fast.ai", "apprentissage profond cours projet python deploiement")],
"nlp": [
 ("Traitement automatique des langues", "Tâches, histoire et applications du TAL.", "fr", 1, 15, "article", W+"Traitement_automatique_des_langues", "langue texte tal introduction"),
 ("معالجة اللغات الطبيعية", "مقدمة إلى معالجة اللغات الطبيعية وتحدياتها.", "ar", 1, 15, "article", AR("معالجة اللغات الطبيعية"), "langue texte tal arabe introduction"),
 ("TF-IDF", "Pondérer les mots d'un document : la base du filtrage par contenu.", "fr", 1, 10, "article", W+"TF-IDF", "langue texte tfidf contenu similarite"),
 ("Cours Hugging Face (NLP / LLM)", "Utiliser et affiner des Transformers, pas à pas.", "en", 2, 120, "cours", "https://huggingface.co/learn", "langue texte transformer llm cours python"),
 ("BERT", "Pré-entraînement bidirectionnel profond pour la compréhension du langage.", "en", 3, 50, "article scientifique", A+"1810.04805", "langue transformer bert preentrainement"),
 ("Retrieval-Augmented Generation", "Ancrer les réponses d'un LLM dans des documents.", "en", 3, 45, "article scientifique", A+"2005.11401", "langue llm recherche documents generation"),
 ("LoRA : affiner un LLM à moindre coût", "Adaptation de rang faible des grands modèles.", "en", 3, 40, "article scientifique", A+"2106.09685", "langue llm affinage factorisation"),
 ("Grand modèle de langage", "Fonctionnement, usages et limites des LLM.", "fr", 2, 20, "article", W+"Grand_modèle_de_langage", "langue llm transformer limites hallucination")],
"blockchain": [
 ("Blockchain : principes", "Registre distribué, blocs, consensus.", "fr", 1, 20, "article", W+"Blockchain", "blockchain registre consensus introduction"),
 ("سلسلة الكتل", "مدخل بالعربية إلى تقنية سلسلة الكتل.", "ar", 1, 15, "article", AR("سلسلة الكتل"), "blockchain registre consensus introduction"),
 ("Bitcoin: A Peer-to-Peer Electronic Cash System", "Le livre blanc de Satoshi Nakamoto.", "en", 2, 30, "article scientifique", "https://bitcoin.org/bitcoin.pdf", "blockchain bitcoin preuve travail consensus"),
 ("Documentation développeur Ethereum", "Comptes, transactions, contrats intelligents.", "en", 2, 60, "documentation", "https://ethereum.org/en/developers/docs/", "blockchain ethereum contrats intelligents developpement"),
 ("Solidity", "Référence du langage des contrats intelligents.", "en", 3, 90, "documentation", "https://docs.soliditylang.org", "blockchain solidity contrats intelligents programmation"),
 ("Fonction de hachage cryptographique", "Propriétés et rôle dans l'intégrité des données.", "fr", 2, 15, "article", W+"Fonction_de_hachage_cryptographique", "blockchain hachage cryptographie integrite securite"),
 ("Arbre de Merkle", "Vérifier efficacement l'intégrité d'un grand ensemble de données.", "fr", 2, 10, "article", W+"Arbre_de_Merkle", "blockchain hachage merkle integrite"),
 ("Verifiable Credentials (W3C)", "Diplômes et attestations numériques vérifiables.", "en", 3, 60, "documentation", "https://www.w3.org/TR/vc-data-model-2.0/", "blockchain diplomes certification identite education")],
"la": [
 ("Learning analytics", "Mesurer et analyser les traces d'apprentissage.", "en", 1, 20, "article", E+"Learning_analytics", "traces apprentissage analyse education introduction"),
 ("Educational data mining", "Méthodes de fouille de données éducatives.", "en", 1, 20, "article", E+"Educational_data_mining", "traces apprentissage fouille donnees education"),
 ("Le dataset OULAD", "Article descriptif du jeu de données utilisé dans ce projet.", "en", 2, 30, "article scientifique", "https://www.nature.com/articles/sdata2017171", "traces apprentissage dataset education lms"),
 ("Deep Knowledge Tracing", "Suivre les connaissances d'un apprenant avec un réseau récurrent.", "en", 3, 40, "article scientifique", A+"1506.05908", "traces apprentissage connaissances neurones sequence"),
 ("Society for Learning Analytics Research", "Ressources, conférences et manuel libre du domaine.", "en", 2, 30, "site", "https://www.solaresearch.org", "traces apprentissage analyse communaute education"),
 ("Guide pandas", "Manipuler des traces d'apprentissage en Python.", "en", 1, 60, "documentation", "https://pandas.pydata.org/docs/user_guide/index.html", "analyse donnees python pandas traces"),
 ("Test A/B", "Comparer deux versions d'un service de façon rigoureuse.", "fr", 1, 10, "article", W+"Test_A/B", "ab test experience statistique evaluation"),
 ("Taille d'effet", "Au-delà de la p-value : le d de Cohen.", "fr", 2, 15, "article", W+"Taille_d'effet", "ab test statistique cohen evaluation")],
"pedago": [
 ("Taxonomie de Bloom", "Classer les objectifs pédagogiques du simple au complexe.", "fr", 1, 15, "article", W+"Taxonomie_de_Bloom", "pedagogie objectifs bloom evaluation introduction"),
 ("Classe inversée", "Principes, bénéfices et limites.", "fr", 1, 15, "article", W+"Classe_inversée", "pedagogie classe inversee methode"),
 ("تعليم إلكتروني", "مفهوم التعليم الإلكتروني وأنواعه.", "ar", 1, 15, "article", AR("تعليم إلكتروني"), "pedagogie elearning plateforme introduction"),
 ("Documentation Moodle", "Concevoir un cours et des activités sur la plateforme.", "en", 2, 45, "documentation", "https://docs.moodle.org", "pedagogie moodle lms plateforme cours"),
 ("Zone proximale de développement", "Vygotski et le bon niveau de difficulté.", "fr", 2, 10, "article", W+"Zone_proximale_de_développement", "pedagogie difficulte vygotski apprentissage"),
 ("Système tutoriel intelligent", "Architecture et exemples de tuteurs adaptatifs.", "en", 2, 20, "article", E+"Intelligent_tutoring_system", "pedagogie tuteur adaptatif education intelligent"),
 ("Répétition espacée", "Organiser ses révisions pour retenir plus longtemps.", "fr", 1, 10, "article", W+"Répétition_espacée", "pedagogie memoire revision apprentissage"),
 ("FUN MOOC", "Catalogue de cours universitaires francophones gratuits.", "fr", 1, 30, "site", "https://www.fun-mooc.fr", "pedagogie mooc cours catalogue plateforme")],
"ethique": [
 ("CNDP : protection des données au Maroc", "Le site de la Commission nationale et les textes de la loi 09-08.", "fr", 1, 20, "site", "https://www.cndp.ma", "vie privee loi donnees personnelles maroc ethique"),
 ("خصوصية المعلومات", "مفهوم خصوصية البيانات الشخصية.", "ar", 1, 10, "article", AR("خصوصية المعلومات"), "vie privee donnees personnelles introduction ethique"),
 ("Bulle de filtres", "Quand la personnalisation enferme.", "fr", 1, 10, "article", W+"Bulle_de_filtres", "ethique bulle filtres recommandation diversite"),
 ("Federated Averaging (McMahan et al.)", "Entraîner un modèle sans centraliser les données.", "en", 3, 45, "article scientifique", A+"1602.05629", "vie privee federe apprentissage ethique local"),
 ("Federated Collaborative Filtering", "Le filtrage collaboratif sans envoyer les historiques.", "en", 3, 40, "article scientifique", A+"1901.09888", "vie privee federe recommandation filtrage collaboratif"),
 ("Confidentialité différentielle", "Quantifier ce qu'un résultat révèle d'un individu.", "fr", 2, 20, "article", W+"Confidentialité_différentielle", "vie privee confidentialite bruit donnees personnelles"),
 ("Biais algorithmique", "Origines, exemples et conséquences.", "fr", 1, 15, "article", W+"Biais_algorithmique", "ethique biais equite algorithme"),
 ("Fairness (machine learning)", "Parité statistique, égalité des chances et leurs tensions.", "en", 2, 25, "article", E+"Fairness_(machine_learning)", "ethique equite biais parite apprentissage")]}
items = [dict(id=f"{t}-{k+1}", theme=t, titre=a, description=b, langue=c, niveau=n, duree=m, type=y, url=u, mots=w)
         for t, l in C.items() for k, (a, b, c, n, m, y, u, w) in enumerate(l)]
assert len(items) == 64
# question | bonne réponse | deux distracteurs
Q = {
"recsys": [("Que décrit la sparsité d'une matrice d'interactions ?", "La part de cases non observées", "Le nombre d'utilisateurs", "Le bruit des notes"),
 ("Quelle approche souffre le plus d'un item totalement nouveau ?", "Le filtrage collaboratif", "Le filtrage par contenu", "Les règles par thème"),
 ("Que mesure le nDCG@K ?", "La qualité de l'ordre du Top-K", "La diversité de la liste", "La latence"),
 ("Dans MMR, diminuer λ favorise…", "La diversité", "La pertinence", "La popularité"),
 ("SASRec exploite principalement…", "L'ordre des interactions", "Le prix des items", "L'âge des utilisateurs"),
 ("Un split temporel strict sert à…", "Éviter d'utiliser le futur", "Accélérer l'apprentissage", "Équilibrer les classes")],
"ml": [("Un modèle excellent en entraînement et mauvais en test est en…", "Surapprentissage", "Sous-apprentissage", "Convergence"),
 ("La descente de gradient modifie les paramètres…", "Dans le sens opposé au gradient", "Dans le sens du gradient", "Au hasard"),
 ("La classification est une tâche…", "Supervisée", "Non supervisée", "Sans données"),
 ("Le jeu de validation sert à…", "Choisir les hyperparamètres", "Mesurer le score final", "Augmenter les données"),
 ("Epsilon-greedy explore avec une probabilité…", "ε", "1 − ε", "0"),
 ("La régularisation L2 pénalise…", "Les grands poids", "Les petites données", "Les classes rares")],
"dl": [("À quoi sert la rétropropagation ?", "Calculer les gradients", "Charger les données", "Réduire la mémoire"),
 ("La fonction ReLU vaut…", "max(0, x)", "1/(1+x)", "x²"),
 ("Le mécanisme central des Transformers est…", "L'attention", "La convolution", "Le pooling"),
 ("Le masque causal empêche de…", "Regarder les positions futures", "Regarder les positions passées", "Apprendre les biais"),
 ("Une époque correspond à…", "Un passage complet sur les données", "Un pas de gradient", "Une couche du réseau"),
 ("Adam combine le moment et…", "Un pas adaptatif par paramètre", "Une recherche exhaustive", "Un arbre de décision")],
"nlp": [("Dans TF-IDF, un mot présent partout a un poids…", "Faible", "Élevé", "Négatif"),
 ("BERT est préentraîné en…", "Prédisant des mots masqués", "Traduisant des images", "Classant des nœuds"),
 ("Un token est…", "Une unité de texte traitée par le modèle", "Une clé de chiffrement", "Une couche du réseau"),
 ("Le RAG réduit surtout…", "Les réponses non ancrées dans des sources", "La taille des images", "Le nombre de langues"),
 ("Une « hallucination » de LLM est…", "Une affirmation plausible mais fausse", "Une panne réseau", "Un mot rare"),
 ("La similarité cosinus compare…", "L'orientation de deux vecteurs", "Leur longueur seulement", "Leur date")],
"blockchain": [("Que contient chaque bloc pour former la chaîne ?", "Le hachage du bloc précédent", "Le mot de passe du mineur", "La liste des pays"),
 ("Le consensus sert à…", "S'accorder sur l'état du registre", "Chiffrer les disques", "Compresser les blocs"),
 ("Un contrat intelligent est…", "Un programme exécuté sur la blockchain", "Un contrat papier scanné", "Un type de portefeuille"),
 ("Une fonction de hachage cryptographique est…", "Difficile à inverser", "Toujours réversible", "Aléatoire à chaque appel"),
 ("Pourquoi éviter d'écrire des données personnelles on-chain ?", "Elles deviennent quasi ineffaçables", "Elles sont trop colorées", "Elles accélèrent le réseau"),
 ("Un arbre de Merkle permet de…", "Vérifier l'intégrité efficacement", "Miner plus vite", "Créer des comptes")],
"la": [("Les learning analytics étudient…", "Les traces d'apprentissage", "Les réseaux électriques", "Le cours des actions"),
 ("Cliquer 5 fois sur une ressource peut signifier…", "Une difficulté", "Toujours un fort intérêt", "Une erreur du serveur"),
 ("Le d de Cohen mesure…", "La taille d'effet", "La p-value", "La variance seule"),
 ("Dans un A/B test, la randomisation sert à…", "Rendre les groupes comparables", "Gagner du temps", "Augmenter la p-value"),
 ("Le knowledge tracing estime…", "La maîtrise des compétences dans le temps", "La vitesse de connexion", "Le coût d'un cours"),
 ("OULAD provient de…", "L'Open University", "L'ENS de Meknès", "Wikipedia")],
"pedago": [("Au sommet de la taxonomie de Bloom révisée, on trouve…", "Créer", "Mémoriser", "Comprendre"),
 ("Dans la classe inversée, la théorie se découvre…", "Avant la séance", "Uniquement à l'examen", "Jamais"),
 ("La zone proximale de développement correspond à…", "Ce qu'on réussit avec une aide", "Ce qu'on sait déjà faire", "Ce qui est impossible"),
 ("La répétition espacée améliore…", "La rétention à long terme", "La vitesse de frappe", "La taille du groupe"),
 ("Une évaluation formative sert à…", "Guider l'apprentissage en cours", "Certifier en fin de parcours", "Classer les établissements"),
 ("Un LMS est…", "Une plateforme de gestion de l'apprentissage", "Un langage de programmation", "Un modèle de langue")],
"ethique": [("La loi marocaine 09-08 porte sur…", "La protection des données personnelles", "Le droit d'auteur", "Le commerce extérieur"),
 ("En apprentissage fédéré, ce qui quitte l'appareil est…", "Une mise à jour du modèle", "L'historique brut", "Le mot de passe"),
 ("Un petit ε en confidentialité différentielle signifie…", "Une protection plus forte", "Une protection plus faible", "Aucun bruit"),
 ("Pseudonymiser, c'est…", "Remplacer l'identité par un identifiant", "Supprimer toutes les données", "Publier les données"),
 ("L'égalité des chances compare…", "Le taux de vrais positifs entre groupes", "La taille des groupes", "Le prix des modèles"),
 ("Une bulle de filtres apparaît quand…", "Le système ne montre que du similaire", "Le réseau est lent", "Le catalogue est trop diversifié")]}
quiz = {t: [dict(q=q, bonne=a, autres=[b, c]) for q, a, b, c in l] for t, l in Q.items()}
json.dump(dict(themes=THEMES, items=items), open(R/"catalogue.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
json.dump(quiz, open(R/"quiz.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
print(len(items), "ressources", {l: sum(i["langue"] == l for i in items) for l in ("fr", "en", "ar")}, sum(map(len, quiz.values())), "questions")
