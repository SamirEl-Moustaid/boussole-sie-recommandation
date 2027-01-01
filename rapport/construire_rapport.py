"""Construit rapport/Rapport_Piste4_ElMoustaid_Mansouri.docx (et .pdf si LibreOffice est présent) à partir de resultats/*.json.
Les zones surlignées restent à compléter ; celles du terrain se remplissent après exécution du notebook 05."""
import copy, json, re, shutil, subprocess, tempfile, zipfile
from pathlib import Path
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ICI = Path(__file__).resolve().parent; RES = ICI.parent / "resultats"; FIG = RES / "figures"
J = lambda n: json.load(open(RES / n, encoding="utf8"))
E, BL, F, S, CH = J("01_eda.json"), J("02_baselines.json"), J("03_fedseq.json"), J("04_simulation.json"), J("charge.json")
T = J("05_terrain.json"); OKT = T.get("disponible")
n = lambda x, d=3: f"{x:.{d}f}".replace(".", ","); mil = lambda x: f"{int(x):,}".replace(",", " "); pc = lambda x, d=1: n(100 * x, d) + " %"
H, M, SE = F["test"]["Hybride (sans MMR)"], F["test"]["Hybride + MMR (λ=0,8)"], F["test"]["FedSeq seul"]; P7 = BL["Popularité récente (7 j)"]
c30 = next(c for c in CH if c["cible"] == "plateforme" and c["utilisateurs"] == 30); o30 = next(c for c in CH if c["cible"] == "oulad" and c["utilisateurs"] == 30)
cold = {c["n"]: c for c in F["cold"]}; lam = {l["lam"]: l for l in F["lam"]}; dp = F["dp"]; AB = {a["mesure"]: a for a in S["ab"]}; ABN = {a["mesure"]: a for a in S["ab_neutre"]}
gm = sum(F["graines"]) / 3; gs = (sum((g - gm) ** 2 for g in F["graines"]) / 2) ** .5
TER_OK, TER_KO = "Sur le terrain, 11 étudiants ont été actifs, pour un objectif de 20 à 30, en une vingtaine d’heures : l’échantillon est peu puissant, volontaire et sujet à l’auto-sélection.", "La collecte de terrain n’a pas encore de résultat à la date du dépôt ; l’efficacité auprès de vrais étudiants reste donc à démontrer, et l’échantillon, petit et volontaire, sera peu puissant."
ABS = f" A field trial with {T['TN']['U'] + T['TA']['U']} students and {T['TN']['interactions'] + T['TA']['interactions']} interactions showed no significant completion gain (p = {T['ab']['completion']['p']:.2f})." if OKT else ""
TODO = lambda t: f"[[À COMPLÉTER : {t}]]"
ACC, FONT = RGBColor(0x1F, 0x6F, 0x8B), "Calibri"
TITRE = "Boussole SIE : recommander des ressources éducatives sans centraliser les historiques"


def omml(tex):
    """LaTeX -> équation Word native, via pandoc."""
    pd = shutil.which("pandoc")
    if not pd:
        import pypandoc; pd = pypandoc.get_pandoc_path()
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([pd, "-f", "markdown", "-o", d + "/e.docx"], input=f"${tex}$", text=True, check=True, encoding="utf8")
        x = Document(d + "/e.docx")
        return copy.deepcopy(next(x.element.body.iter(qn("m:oMath"))))


def construire(pages, sortie):
    D = Document(); sec = D.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7); sec.left_margin = sec.right_margin = Cm(2.4); sec.top_margin = sec.bottom_margin = Cm(2.2)
    L = 16.2
    st = D.styles; st["Normal"].font.name = FONT; st["Normal"].font.size = Pt(11); st["Normal"].element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    st["Normal"].paragraph_format.space_after = Pt(6); st["Normal"].paragraph_format.line_spacing = 1.08
    for k, sz, av, ap in ((1, 15, 16, 6), (2, 12.5, 10, 4)):
        s = st[f"Heading {k}"]; s.font.name = FONT; s.font.size = Pt(sz); s.font.bold = True; s.font.color.rgb = RGBColor(0x19, 0x19, 0x19)
        rf = s.element.get_or_add_rPr().get_or_add_rFonts(); [rf.attrib.pop(qn("w:" + a), None) for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme")]; [rf.set(qn("w:" + a), FONT) for a in ("ascii", "hAnsi", "eastAsia", "cs")]
        s.paragraph_format.space_before = Pt(av); s.paragraph_format.space_after = Pt(ap); s.paragraph_format.keep_with_next = True
    D.core_properties.title = TITRE; D.core_properties.author = "Samir El-Moustaid, Omar Mansouri"; D.core_properties.language = "fr-FR"
    lg = OxmlElement("w:lang"); lg.set(qn("w:val"), "fr-FR"); st["Normal"].element.get_or_add_rPr().append(lg)

    def runs(p, t, size=None, color=None):
        """**gras**, *italique*, $math$, [[à compléter]]"""
        for m in re.split(r"(\*\*.+?\*\*|\[\[.+?\]\]|\$.+?\$|\*[^*]+?\*)", t):
            if not m: continue
            if m.startswith("$"): p._p.append(omml(m[1:-1])); continue
            r = p.add_run(m.strip("*") if m[0] == "*" else m[1:-1] if m.startswith("[[") else m)
            if m.startswith("**"): r.bold = True
            elif m[0] == "*": r.italic = True
            elif m.startswith("[["): r.font.highlight_color = WD_COLOR_INDEX.YELLOW
            if size: r.font.size = Pt(size)
            if color is not None: r.font.color.rgb = color
        return p
    def P(t, al="j", **k):
        p = D.add_paragraph(); p.alignment = {"j": WD_ALIGN_PARAGRAPH.JUSTIFY, "c": WD_ALIGN_PARAGRAPH.CENTER, "g": WD_ALIGN_PARAGRAPH.LEFT}[al]
        return runs(p, t, **k)
    def puces(l):
        for t in l:
            p = D.add_paragraph(style="List Bullet"); p.paragraph_format.space_after = Pt(3); p.alignment = WD_ALIGN_PARAGRAPH.LEFT; runs(p, t)
    def eq(t): p = D.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p._p.append(omml(t))
    def titre(k, t): D.add_heading(t, k)
    def bord(tc, **b):
        pr = tc._tc.get_or_add_tcPr(); e = OxmlElement("w:tcBorders")
        for c in ("top", "bottom"):
            if c in b: x = OxmlElement("w:" + c); x.set(qn("w:val"), "single"); x.set(qn("w:sz"), str(b[c])); x.set(qn("w:color"), "444444"); e.append(x)
        pr.append(e)
    def tableau(cap, lignes, larg, size=9.5, entete=True, label=True, num=True):
        if cap: p = P(cap, "c", size=10); p.paragraph_format.keep_with_next = True; p.paragraph_format.space_before = Pt(6)
        t = D.add_table(len(lignes), len(larg)); t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
        for i, l in enumerate(lignes):
            tp = t.rows[i]._tr.get_or_add_trPr(); x = OxmlElement("w:cantSplit"); tp.append(x)
            if not i and entete: x = OxmlElement("w:tblHeader"); tp.append(x)
            for j, v in enumerate(l):
                c = t.cell(i, j); c.width = Cm(larg[j]); p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(2); p.paragraph_format.space_before = Pt(2); p.paragraph_format.line_spacing = 1
                if i < len(lignes) - 1 and len(lignes) < 12: p.paragraph_format.keep_with_next = True
                gras = (i == 0 and entete) or (j == 0 and label); v = str(v); runs(p, f"**{v}**" if gras and "**" not in v and "[[" not in v and "$" not in v else v, size=size, color=ACC if j == 0 and label and not (i == 0 and entete) else None)
                if num and j and re.fullmatch(r"[\d\s,.%<≈±−+-]*(ms|s)?", v) or (num and j and i == 0): p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                bord(c, **({"top": 10, "bottom": 6} if i == 0 else {"bottom": 10 if i == len(lignes) - 1 else 2}))
        for j, w in enumerate(larg): t.columns[j].width = Cm(w)
        q = D.add_paragraph(); q.paragraph_format.space_after = Pt(4); q.paragraph_format.line_spacing = .6; return t
    def figure(f, w, cap, alt):
        p = D.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next = True; p.paragraph_format.space_after = Pt(2)
        im = p.add_run().add_picture(str(f), width=Cm(w)); im._inline.docPr.set("descr", alt); P(cap, "c", size=10)
    def saut(): D.add_page_break()

    # ------------------------------------------------------------ page de garde (gabarit)
    p = D.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.add_run().add_picture(str(ICI / "logo.png"), width=Cm(7.4))._inline.docPr.set("descr", "Logos de l'Université Moulay Ismaïl et de l'ENS de Meknès")
    P("**Master 2 — Systèmes Intelligents pour l’Éducation (M2 SIE)**", "c", size=13); P("Année universitaire 2026–2027", "c")
    P("Module : *Technologie Blockchain et Systèmes de Recommandation*", "c", size=10).paragraph_format.space_after = Pt(0); P("Élément : *Systèmes de Recommandation pour l’Éducation*", "c", size=10)
    p = P("**RAPPORT DE MINI-PROJET**", "c", size=10, color=RGBColor(0x55, 0x60, 0x7A)); p.paragraph_format.space_before = Pt(56)
    P(f"**{TITRE}**", "c", size=20, color=ACC); P("*Piste 4 — Architecture hybride Switching : apprentissage fédéré (FedSeq) et inférence sur l’appareil*", "c", size=12).paragraph_format.space_after = Pt(34)
    tableau(None, [["N° du groupe", "04"], ["Réalisé par (Binôme)", f"Samir EL-MOUSTAID — Cohorte : M2 – TA"], ["", f"Omar MANSOURI — Cohorte : M2 – TA"], ["Encadrant", "Pr. Abdelaaziz Hessane (ENS Meknès)"],
        ["Piste technologique", "Piste 4 — Vie privée par conception (Loi 09-08)"], ["Dataset(s) & Modèles", "OULAD (présentation 2014J) — Hybride Switching : FedSeq / popularité et profil déclaré, re-ranking MMR"], ["Lien du dépôt / Démo", "https://github.com/SamirEl-Moustaid/boussole-sie-recommandation — https://plateforme-production-c3bad9d4.up.railway.app"], ["Date de dépôt", "1er janvier 2027"]], [4.6, 9.8], size=11, entete=False, num=False)
    saut()

    # ------------------------------------------------------------ résumé, abstract, table
    def tete(t): p = P(f"**{t}**", "g", size=15); p.paragraph_format.space_before = Pt(6); p.paragraph_format.keep_with_next = True
    ter = (f"Sur le terrain, {T['TN']['U'] + T['TA']['U']} étudiants TN/TA ont produit {T['TN']['interactions'] + T['TA']['interactions']} interactions réelles, sans gain de complétion démontré (p = {n(T['ab']['completion']['p'], 2)})." if OKT else f"Interactions réelles TN/TA : collecte ouverte le 31 décembre 2026, sans résultat à la date du dépôt.")
    tete("Résumé")
    P(f"Face à l’abondance de ressources numériques, l’étudiant a besoin d’être guidé, mais les recommandeurs classiques exigent de centraliser son historique d’apprentissage. Nous concevons Boussole SIE, une plateforme où cet historique est conservé sur l’appareil. L’architecture est un hybride *Switching* : une branche froide (popularité récente et profil déclaré) sert les nouveaux étudiants ; dès trois signaux positifs, FedSeq, un modèle séquentiel entraîné par apprentissage fédéré, prend le relais dans le navigateur, suivi d’un re-ranking MMR. Sur OULAD ({mil(E['U'])} étudiants, split temporel strict), l’hybride diversifié atteint un nDCG@10 de {n(M['nDCG@10'])}, contre {n(P7['nDCG@10'])} pour la popularité récente et {n(BL['SVD']['nDCG@10'])} pour SVD, avec une ILD de {n(M['ILD'], 2)} et une couverture de {pc(M['Coverage'], 0)}. En démarrage à froid complet, l’aiguillage double le nDCG de FedSeq seul. La plateforme FastAPI répond en {n(c30['p95'], 1)} ms au P95 en test de charge local. {ter} Consentement éclairé, pseudonymes, journaux sans identité et droit à l’effacement traduisent la Loi 09-08 dans le code. La confidentialité différentielle forte, elle, coûte trop de précision à cette échelle.")
    P("**Mots-clés :** Systèmes de recommandation éducatifs ; Hybridation ; Apprentissage fédéré ; Inférence sur l’appareil ; Déploiement FastAPI ; Tableau de bord temps réel ; Éthique et Loi 09-08.", "g")
    tete("Abstract")
    P(f"Students face an overload of digital resources, yet conventional recommenders require centralising their learning history. We present Boussole SIE, a platform that keeps this history on the student’s device. It uses a switching hybrid: a cold branch (recent popularity and declared profile) serves newcomers, and after three positive signals FedSeq, a lightweight sequential model trained with federated averaging, takes over inside the browser, followed by MMR re-ranking. On OULAD ({E['U']:,} students, strict temporal split), the diversified hybrid reaches an nDCG@10 of {M['nDCG@10']:.3f}, against {P7['nDCG@10']:.3f} for recent popularity and {BL['SVD']['nDCG@10']:.3f} for SVD. Under a full cold start, switching doubles the nDCG of FedSeq alone. The FastAPI service answers within {c30['p95']:.1f} ms at P95 in a local load test.{ABS} Informed consent, pseudonyms, identity-free logs and a working erasure option implement Moroccan Law 09-08. Strong client-level differential privacy, however, costs too much accuracy at this scale.")
    P("**Keywords:** Educational Recommender Systems; Hybrid Architecture; Federated Learning; On-Device Inference; Real-Time Monitoring; Ethical AI.", "g")
    saut(); tete("Table des matières")
    for k, t, pg in pages:
        p = D.add_paragraph(); p.paragraph_format.space_after = Pt(1); p.paragraph_format.space_before = Pt(6 if k == 1 else 0); p.paragraph_format.left_indent = Cm(0 if k == 1 else .7)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(L), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS if k == 2 else WD_TAB_LEADER.SPACES); r = p.add_run(t); r.font.color.rgb = ACC; r.bold = k == 1; p.add_run(f"\t{pg}").bold = k == 1
    saut()

    # ------------------------------------------------------------ 1
    titre(1, "1 Introduction, problématique éducative et justification de l’hybridation"); titre(2, "1.1 Contexte pédagogique et formulation du problème")
    P("Un étudiant du M2 SIE dispose de cours en ligne, d’articles, de documentations et de vidéos en quantité presque illimitée. Cet excès de choix freine la décision. Le contexte universitaire marocain ajoute trois contraintes : les ressources sont en français, en arabe et en anglais ; les prérequis varient beaucoup, en particulier entre le Temps Normal (TN) et le Temps Aménagé (TA) ; l’accès au réseau est inégal. Les recommandeurs éducatifs y répondent en exploitant les traces d’apprentissage [1, 2]. Or ces traces sont sensibles : elles révèlent les difficultés, le rythme et les lacunes d’une personne.")
    P("Notre question est donc : **peut-on recommander efficacement la prochaine ressource à étudier sans constituer une base centrale des historiques individuels, et à quel prix ?**")
    P("Soit $\\mathcal{U}$ l’ensemble des étudiants, $\\mathcal{I}$ celui des ressources et $R\\in\\mathbb{R}^{|\\mathcal{U}|\\times|\\mathcal{I}|}$ la matrice d’utilité. À l’instant $t$, on cherche les $K$ ressources non encore consultées qui maximisent l’utilité estimée. Dans notre cadre, la ligne $R_u$ n’est connue que de l’appareil de $u$. Les signaux explicites sont la note (1 à 5) et la satisfaction ; les signaux implicites sont le clic, le temps de consultation, la complétion et le score au mini-quiz. Un clic seul n’est jamais considéré comme une preuve d’intérêt.")
    titre(2, "1.2 Choix de la piste état de l’art et justification de l’architecture hybride")
    P("La Piste 4 répond directement à la question posée. L’apprentissage fédéré [13] entraîne un modèle commun à partir de mises à jour calculées sur les appareils ; son application au filtrage collaboratif est établie [14]. Nous y ajoutons l’inférence locale : l’appareil télécharge le modèle global et calcule lui-même ses recommandations. Comme SASRec [7], FedSeq exploite l’ordre des interactions, mais remplace l’attention [6] par une décroissance exponentielle : le calcul tient dans un navigateur et l’explication reste exacte.")
    P("Aucun modèle ne suffit seul. Nous avons examiné les quatre patrons d’hybridation du Chapitre 3 [4] selon les critères de décision du cours (volume d’historique, démarrage à froid, coût, explicabilité) :")
    puces(["**Weighted** : combine tous les scores en permanence. Il impose de calibrer des échelles différentes et dégrade FedSeq en y mêlant des signaux plus faibles.", "**Cascade** : suppose une récupération côté serveur, qui devrait connaître l’historique pour être pertinente.", "**Feature Combination** : fusionne profil et historique dans un seul modèle ; le profil déclaré sortirait alors dans les gradients.",
           "**Switching (retenu)** : une règle simple, vérifiable sur l’appareil, choisit la branche. Chaque branche n’utilise que les données dont elle a besoin."])
    P(f"L’aiguillage compense les faiblesses de chaque brique. *Cold-start étudiant* : avec moins de τ = 3 signaux positifs, FedSeq n’a presque rien à encoder ; la branche froide utilise le questionnaire et la popularité agrégée. *Historique périmé* : après δ = 30 jours sans activité, on revient à la branche froide. *Sparsité* : l’agrégation fédérée mutualise les signaux. *Cold-start item* : une ressource nouvelle reçoit un embedding issu de son contenu TF-IDF. *Sur-spécialisation* : le re-ranking MMR [16] agit sur les deux branches. Les seuils τ et δ ont été fixés sur les données de validation (section 3.3).")

    # ------------------------------------------------------------ 2
    titre(1, "2 Stratégie de données, prétraitement et engagement terrain TN/TA"); titre(2, "2.1 Dataset public et analyse exploratoire")
    P(f"OULAD [17] décrit {mil(E['etudiants'])} étudiants de l’Open University, {mil(E['inscriptions'])} inscriptions et {n(E['lignes_clics'] / 1e6, 1)} millions de lignes de clics ({n(E['clics'] / 1e6, 1)} millions de clics). Les dates y sont relatives au début de chaque présentation et les ressources changent d’une présentation à l’autre. Mélanger les présentations fausserait la chronologie. Nous retenons donc la présentation **2014J** : sept modules qui démarrent ensemble, si bien qu’une même coupe vaut pour tous.")
    P(f"**Nettoyage.** Les reclics sont repliés sur la première consultation, car répéter peut signaler une difficulté. Les séquences sont triées par jour. Il reste {mil(E['U'])} étudiants, {mil(E['I'])} ressources et {mil(E['paires'])} paires étudiant-ressource.")
    eq(r"\text{Sparsité}=1-\frac{\text{nombre d'interactions observées}}{|\mathcal{U}|\times|\mathcal{I}|}=1-\frac{" + mil(E['paires']).replace(" ", r"\,") + "}{" + mil(E['U']).replace(" ", r"\,") + r"\times " + mil(E['I']).replace(" ", r"\,") + "}=" + n(100 * E['sparsite'], 2).replace(",", "{,}") + r"\,\%")
    sp = E["split"]
    P(f"Restreinte aux modules suivis, la sparsité est de {pc(E['sparsite_modules'])}. Les 20 % de ressources les plus vues concentrent {pc(E['part20'], 0)} des interactions (figure 1). Le **split temporel est strict** : entraînement avant le jour 120, validation sur [120, 150), test sur [150, 180). Le modèle final est réentraîné avant le jour 150, puis évalué une seule fois sur {mil(F['n_test'])} étudiants. Au jour 150, {sp[1]['items_froids']} ressources ont moins de cinq consultations et portent {pc(sp[1]['part_positifs_froids'])} des positifs du test.")
    figure(FIG / "eda.png", 15.6, "Figure 1 : longue traîne, activité par étudiant et apparition des ressources au cours du semestre (OULAD 2014J).", "Trois graphiques : distribution en longue traîne, histogramme des ressources par étudiant, part cumulée du catalogue observé")
    titre(2, "2.2 Évaluation critique des données synthétiques par Agents IA (si applicable)")
    P(f"Nous avons utilisé des agents synthétiques pour éprouver la plateforme avant son ouverture, **jamais pour entraîner le modèle servi aux étudiants**. Ils tournent sur une instance séparée, avec sa propre base et un bandeau « simulation ». Ce sont des agents à règles probabilistes, et non des LLM : aucun prompt n’est en jeu. Cinq personas (développeur IA, enseignant en reprise, data analyst, curieux de la blockchain, arabophone débutant) déclarent un ou deux thèmes et gardent un intérêt caché. La probabilité d’ouvrir une ressource dépend du thème, de la langue, du niveau et de la position. Une campagne compte 40 agents et environ 800 interactions.")
    P(f"**Apports.** Les agents ont révélé deux défauts que nous avons corrigés : des rangs manquants étaient ignorés, ce qui gonflait le score de l’hybride ; les ex æquo de popularité suivaient l’ordre du catalogue, ce qui rendait deux thèmes invisibles.")
    P(f"**Limites.** Le comportement est homogène et le piège du clic est décrété (12 % des ouvertures), sans difficulté réelle derrière. Surtout, l’évaluation est circulaire : l’hybride recommande les thèmes déclarés et les agents sont programmés pour les aimer. Un contrôle négatif le confirme. Avec des agents indifférents au contenu, l’écart de complétion entre l’hybride et la popularité passe de +{n(100 * AB['completion']['ecart'], 1)} à {n(100 * ABN['completion']['ecart'], 1).replace('-', '−')} point (moyennes sur {S['n_normal']} et {S['n_neutre']} campagnes). La simulation valide la chaîne de mesure, pas l’efficacité pédagogique.")
    titre(2, "2.3 Protocole d’engagement des étudiants M2 (TN et TA)")
    P("L’étudiant ouvre un lien, lit l’écran de consentement et répond à quatre questions : cohorte, thèmes (1 à 5 parmi 8), langues de lecture et niveau. Un pseudonyme aléatoire est créé ; ni nom ni adresse électronique ne sont demandés. Le catalogue compte 64 ressources (22 en français, 35 en anglais, 7 en arabe). Les interactions collectées sont le clic, le temps de consultation, la complétion, un mini-quiz de trois questions, la note et la satisfaction. L’objectif est de 20 à 30 étudiants actifs et de 150 à 250 interactions ; le tableau de bord en suit l’avancement.")
    def lt(co):
        if not OKT: return [f"Terrain SIE (M2 {co})"] + ["—"] * 3 + ["Collecte en cours au dépôt"]
        x = T[co]; return [f"Terrain SIE (M2 {co})", x["U"], x["I"], x["interactions"], f"≥ {pc(x['sparsite_min'], 0)} (borne : les journaux n’ont pas d’identifiant)"]
    ob = S["exemple"]["objectif"]
    tableau("Table 1: Synthèse quantitative des trois sources de données mobilisées.", [["Source", "$|\\mathcal{U}|$", "$|\\mathcal{I}|$", "Interactions", "Sparsité & remarques"],
        ["Dataset public (OULAD 2014J)", mil(E["U"]), mil(E["I"]), mil(E["paires"]), f"{pc(E['sparsite'], 2)} ; paires uniques après repli des reclics"], ["Agents synthétiques (opt.)", ob["inscrits"], 64, ob["interactions"], "Une campagne type ; instance séparée, exclue de tout résultat réel"], lt("TN"), lt("TA")], [4.2, 2.3, 2.3, 2.6, 4.8])

    # ------------------------------------------------------------ 3
    titre(1, "3 Méthodologie algorithmique et évaluation offline"); titre(2, "3.1 Baselines et architecture hybride implémentée")
    P("Tous les modèles reçoivent le même historique et classent les mêmes candidats : les ressources des modules suivis, non encore consultées. Les hyperparamètres sont choisis sur la validation.")
    puces(["**Popularité** : cumulée, et sur les 7 derniers jours. Cette seconde version, ajoutée par honnêteté, est de loin la baseline la plus forte.", "**Item-CF** : cosinus amorti (terme 20), 20 voisins. **SVD** [3] : rang 64.", "**CBF TF-IDF** : OULAD ne fournit ni titre ni texte ; le document se réduit au module, au type d’activité et à la semaine.", "**NCF** [5] : GMF + MLP, dimension 32, 8 époques, 4 négatifs par positif tirés dans les modules suivis."])
    P("**FedSeq.** Chaque étudiant est un client. Son vecteur $u$ est calculé sur l’appareil à partir des ressources vues, de la plus récente ($r_j=0$) à la plus ancienne :")
    eq(r"u=\sum_{j\in H_u} w_j P_j,\qquad w_j=\frac{2^{-r_j/5}}{\sum_{l\in H_u}2^{-r_l/5}},\qquad s(u,i)=u^{\top}Q_i+b_i")
    P("À chaque tour, environ 256 clients choisissent une date passée et apprennent à prédire leurs nouvelles consultations des 30 jours suivants. Ils effectuent 5 pas de descente de gradient locale. La perte est un softmax sur tous les candidats non consultés, donc sans biais d’échantillonnage négatif. Le delta $(\\Delta P,\\Delta Q,\\Delta b)$ est ramené à une norme d’au plus 1, puis le serveur moyenne les deltas et applique Adam (pas 0,02 ; 1 000 tours ; dimension 32).")
    P("**Hybride.** La branche froide sert si $n_u<3$ ou si la dernière activité a plus de 30 jours ; FedSeq sert dans les autres cas. Sur OULAD, la branche froide est la popularité des 7 derniers jours. Le re-ranking MMR (λ = 0,8) sélectionne ensuite dix ressources parmi les cinquante premières, avec une similarité cosinus TF-IDF.")
    titre(2, "3.2 Métriques d’évaluation au-delà de la RMSE")
    P("Conformément au Chapitre 5, l’évaluation combine la qualité de classement (Precision@K, Recall@K, nDCG@K [9], HR@K, MRR) et les métriques de diversité et de couverture :")
    eq(r"\text{ILD}(L)=\frac{2}{|L|(|L|-1)}\sum_{i<j\in L}d(i,j),\quad \text{Coverage}=\frac{|\bigcup_{u}\text{Top-}K(u)|}{|\mathcal{I}|},\quad \text{Novelty}(i)=-\log_2 p(i)")
    P("La distance $d$ vaut un moins le cosinus TF-IDF. La pertinence est binaire : une ressource est pertinente si l’étudiant la consulte pour la première fois dans la fenêtre de test. Les écarts sont accompagnés d’un intervalle de confiance à 95 % par bootstrap apparié sur les étudiants.")
    titre(2, "3.3 Résultats comparatifs offline et étude d’ablation")
    lg_ = lambda nom, m: [nom] + [n(m[k]) for k in ("Prec@10", "Recall@10", "nDCG@10", "ILD", "Coverage")]
    tableau("Table 2: Comparaison offline (split temporel, K = 10) entre baselines, modèle seul et architecture hybride.", [["Modèle", "Prec@10", "Recall@10", "nDCG@10", "ILD", "Coverage"], lg_("Baseline 1 : Popularité cumulée", BL["Popularité (cumulée)"]), lg_("Baseline 1 bis : Popularité 7 jours", P7), lg_("Baseline 2 : Item-CF", BL["Item-CF"]), lg_("Baseline 2 bis : SVD", BL["SVD"]),
        lg_("Baseline 3 : CBF (TF-IDF)", BL["CBF TF-IDF"]), lg_("Baseline 4 : NCF", BL["NCF"]), lg_("Modèle SOTA seul (FedSeq)", SE), lg_("Hybride retenu (sans MMR)", H), lg_("Hybride retenu + MMR (λ = 0,8)", M)], [5.9, 2, 2.1, 2.1, 1.9, 2.1])
    ic = F["ic"]["FedSeq - Pop. 7 j"]; ih = F["ic"]["Hybride - FedSeq"]; im = F["ic"]["MMR - sans MMR"]
    P(f"**Gains réels.** FedSeq dépasse la meilleure baseline de {n(ic[0])} point de nDCG@10 (IC 95 % [{n(ic[1])} ; {n(ic[2])}]), soit {pc(ic[0] / P7['nDCG@10'], 0)}. Sur trois graines, il obtient {n(gm)} ± {n(gs)}. Item-CF, SVD et NCF restent loin derrière, car ils ignorent le calendrier du cours. Se comparer à la seule popularité cumulée aurait laissé croire à un score près de cinq fois meilleur.")
    P(f"**Apport de l’aiguillage.** En moyenne, l’hybride ne fait pas mieux que FedSeq seul (écart {n(ih[0]).replace('-', '−')}, IC [{n(ih[1]).replace('-', '−')} ; {n(ih[2])}]) : seuls {F['n_froid']} étudiants sur {mil(F['n_test'])} relèvent de la branche froide. Son intérêt apparaît quand l’historique manque. Pour un étudiant sans historique, le nDCG@10 passe de {n(cold[0]['FedSeq'])} à {n(cold[0]['Hybride'])} ; avec une seule consultation, de {n(cold[1]['FedSeq'])} à {n(cold[1]['Hybride'])}. La figure 2, établie sur des étudiants absents de l’entraînement, montre le croisement qui fixe τ = 3, et l’inversion après 30 jours d’inactivité qui fixe δ.")
    figure(FIG / "switching.png", 15, "Figure 2 : justification empirique du Switching sur la validation (539 nouveaux étudiants à gauche).", "À gauche, courbes de nDCG selon le nombre de consultations connues ; à droite, barres selon l'ancienneté de la dernière activité")
    P(f"**Effet de λ.** Sur la validation, passer de λ = 1 à 0,8 augmente l’ILD de {n(lam[1.0]['ILD'], 2)} à {n(lam[.8]['ILD'], 2)} pour {n(lam[1.0]['nDCG@10'] - lam[.8]['nDCG@10'])} point de nDCG ; descendre à 0,5 en coûte {n(lam[1.0]['nDCG@10'] - lam[.5]['nDCG@10'])}. Sur le test, MMR coûte {n(-im[0])} point, une perte faible mais statistiquement significative que nous assumons au nom de la diversité.")
    P(f"**Coût de la vie privée.** Le bruit gaussien au niveau client [15] protège tout l’historique d’un étudiant. Pour ε ≈ {n(dp[2]['epsilon'], 0)}, le nDCG@10 tombe à {n(dp[2]['ndcg'])} ; pour ε ≈ {n(dp[3]['epsilon'], 0)}, à {n(dp[3]['ndcg'])}. Ces valeurs sont **inférieures à la popularité récente** : avec moins de 10 000 clients, une garantie forte annule le bénéfice du modèle. À l’inverse, la fédération elle-même ne pénalise pas la précision : la variante centralisée, sans réglage propre, obtient {n(F['centralise']['nDCG@10'])}.")
    q = {x["module"]: x for x in F["qual"]}
    P(f"**Cas d’échec.** Le module DDD est le plus mal servi : nDCG de {n(q['DDD']['nDCG'])} et {pc(q['DDD']['sans_succes'], 0)} d’étudiants sans aucun succès, contre {pc(q['EEE']['sans_succes'], 0)} pour EEE. BBB et DDD cumulent beaucoup de ressources froides (respectivement {pc(q['BBB']['part_positifs_froids'], 0)} et {pc(q['DDD']['part_positifs_froids'], 0)} des positifs). Prêter à ces ressources l’embedding de leurs voisines TF-IDF n’a pas aidé sur OULAD, faute de métadonnées textuelles ({n(F['froids'][0]['ndcg'])} sans, {n(F['froids'][2]['ndcg'])} avec un seuil de cinq consultations) ; ce mécanisme n’est donc pas inclus dans le tableau 2.")

    # ------------------------------------------------------------ 4
    titre(1, "4 Déploiement en production (Chapitre 5) et Tableau de Bord Admin"); titre(2, "4.1 Architecture système déployée")
    P("La figure 3 présente les briques du Chapitre 5 et la frontière de confidentialité : l’historique est conservé à gauche, le serveur ne garde que ce qui est à droite.")
    figure(FIG / "architecture.png", 16, "Figure 3 : architecture implémentée. Les numéros suivent la section 4 de l’énoncé.", "Schéma en deux zones, appareil de l'étudiant et serveur, avec les flux entre frontend, API, modèle, feature store, logs, entrepôt et ETL")
    puces(["**Frontend** : application web sans dépendance. Le module core.js réalise l’aiguillage, le score, MMR, l’explication et l’entraînement local.", "**API FastAPI** : /recommend/{user_id}, /feedback/{user_id}, /admin/metrics et routes fédérées. Les ressources déjà consultées sont exclues ; le Top-K est mis en cache 60 secondes.", "**Feature Store** : profils et descripteurs d’items versionnés côté serveur ; séquences récentes côté appareil.", "**Couche modèle** : FedSeq de dimension 16, sérialisé à chaque version. Il démarre à partir des embeddings TF-IDF des 64 ressources, puis s’affine par fédération. Les embeddings d’OULAD ne sont pas transférables, car les catalogues sont disjoints ; seuls les réglages (τ, δ, λ, demi-vie) sont repris.", "**Logs et monitoring** : événements horodatés à cinq minutes près, sans identifiant ; latences et indicateurs de dérive (PSI, baisse du HR@10).", "**Entrepôt et ETL** : toutes les 10 minutes ou à la demande, chargement en étoile, recalcul de la popularité, puis agrégation fédérée si au moins trois étudiants ont contribué."])
    P(f"Dans la branche fédérée, le Top-10 est calculé par le navigateur. Pour le groupe A et la branche froide, l’appareil transmet au serveur la liste des ressources à exclure ; elle reste en mémoire vive au plus une minute et n’est jamais journalisée. Douze tests automatisés couvrent l’API, dont l’égalité des listes entre JavaScript et Python et la justesse du gradient local. La plateforme est en ligne depuis le 31 décembre 2026 (Railway, volume persistant) : https://plateforme-production-c3bad9d4.up.railway.app.")
    titre(2, "4.2 Tableau de bord administrateur temps réel et latence")
    P("Le tableau de bord est protégé par mot de passe et reçoit un instantané complet toutes les 2 secondes (Server-Sent Events). Ses vues couvrent la section 5 de l’énoncé :")
    puces(["**Classement** : Precision, Recall, nDCG, HR et MRR de l’hybride et des baselines. Juste avant chaque nouveau signal positif, l’appareil calcule le rang que chaque modèle aurait donné à la ressource, et n’envoie que ces rangs.", "**Diversité** : ILD, couverture, nouveauté et curseur λ. Un changement de λ se propage aux étudiants connectés en 4 secondes environ.", "**Éducation** : complétion, quiz, progression, satisfaction et diversité des thèmes, par cohorte.", "**A/B et équité** : t, p-value, d de Cohen, parité statistique, égalité des chances, exposition par langue et par thème.", "**Opérations** : latence, volume, piège du clic, trois alertes de dérive, cycles ETL et versions du modèle."])
    figure(ICI / "capture_admin_haut.png", 14.2, "Figure 4 : tableau de bord, vues principales. Instance de simulation : les valeurs affichées sont synthétiques.", "Capture du tableau de bord : indicateurs clés, classement, diversité et curseur lambda, cohortes, test A/B")
    if OKT: r50, r95, r5 = (n(T["ops"][k], 1) + " ms" for k in ("p50", "p95", "p50")); r5 = pc(T["ops"]["erreurs"], 2); com = f"Instance publique, côté serveur, {T['ops']['n']} appels réels à /recommend"
    else: r50, r95, r5, com = n(c30["p50"], 1) + " ms", n(c30["p95"], 1) + " ms", "0 %", "Test de charge local, 30 utilisateurs simultanés"
    tableau("Table 3: Performances opérationnelles mesurées en conditions de service.", [["Indicateur opérationnel", "Cible cours", "Valeur mesurée", "Commentaire / optimisation"], ["Latence médiane API (P50)", "< 50 ms", r50, com + " ; similarités précalculées, cache Top-K"], ["Latence API (P95)", "< 100 ms", r95, f"{n(o30['p95'], 1)} ms avec le modèle OULAD (1 649 ressources)" + ("" if OKT else " ; hors réseau")],
        ["Durée d’un cycle ETL / ré-entraînement", "—", n(S["exemple"]["etl_ms"], 1) + " ms", "Moyenne sur l’instance de simulation ; l’entraînement local s’exécute sur les appareils"], ["Taux d’erreur HTTP (5xx)", "0%", r5, f"Sur {mil(T['ops']['requetes'])} requêtes réelles" if OKT else f"Sur {mil(sum(c['requetes'] for c in CH))} requêtes de charge"]], [4.6, 2.3, 2.7, 6.6], num=False)
    P("Ces mesures excluent le réseau. Sur l’instance publique, 120 requêtes successives d’un client distant, réseau compris, donnent un P50 de 39 ms et un P95 de 44 ms, sans erreur.")
    titre(2, "4.3 Évaluation online : A/B test ou Multi-Armed Bandit sur les cohortes TN/TA")
    P("Nous avons choisi un A/B test, plus lisible qu’un bandit pour un effectif de 20 à 30 personnes. Le groupe A reçoit la popularité, le groupe B l’hybride avec MMR. L’affectation est aléatoire, équilibrée dans chaque cohorte et persistante. L’unité statistique est l’étudiant. Le critère principal, fixé à l’avance, est le taux de complétion des ressources recommandées ; le score aux quiz et la satisfaction sont secondaires. On rapporte la statistique t à variances inégales, la p-value et le d de Cohen :")
    eq(r"t=\frac{\overline{x}_B-\overline{x}_A}{\sqrt{\dfrac{s_A^2}{n_A}+\dfrac{s_B^2}{n_B}}}")
    if OKT:
        fx = lambda v, d=3: "—" if v is None else n(v, d).replace("-", "−")
        for k, nom in (("completion", "taux de complétion"), ("quiz", "score aux quiz (%)"), ("satisfaction", "satisfaction (1 à 5)")):
            a = T["ab"][k]; P(f"**Terrain, {nom}** : A = {fx(a['A'])} (n = {a['nA']}), B = {fx(a['B'])} (n = {a['nB']}), t = {fx(a['t'], 2)}, p = {fx(a['p'])}, d = {fx(a['d'], 2)}.")
        b, v = T["biais"], T["listes_B"]
        P(f"**Lecture.** Le terrain ne montre **aucun avantage de l’hybride** : sur le critère principal, l’écart observé est même en faveur de la popularité, sans être significatif. Avec {T['ab']['completion']['nA']} et {T['ab']['completion']['nB']} étudiants, le test ne permet de conclure dans aucun sens. De plus, {v['total'] - v['appareil']} des {v['total']} listes du groupe B viennent de la branche froide : les sessions ont été trop courtes pour évaluer FedSeq. L’hybride a en revanche exposé {pc(T['couverture']['B'], 0)} du catalogue, contre {pc(T['couverture']['A'], 0)} pour la popularité.")
        P(f"**Classement en ligne.** Sur {T['n_rangs']} signaux positifs, le nDCG@10 est de {n(T['ndcg']['hybride'])} pour l’hybride, {n(T['ndcg']['popularite'])} pour la popularité, {n(T['ndcg']['cbf'])} pour CBF et {n(T['ndcg']['fedseq'])} pour FedSeq seul. Ce léger avantage n’est pas une preuve : chaque modèle gagne surtout dans le groupe où il a choisi les listes (popularité {n(b['A']['popularite'])} contre {n(b['A']['hybride'])} en A ; {n(b['B']['popularite'])} contre {n(b['B']['hybride'])} en B), signature d’un biais d’exposition.")
    else: P("**Résultats réels (TN/TA).** " + "La plateforme a été ouverte aux étudiants le 31 décembre 2026. À la date du dépôt, les données sont insuffisantes pour conduire le test : nous ne rapportons donc aucun résultat réel, et les résultats simulés ci-dessous ne les remplacent pas. Le protocole, le critère principal et l’analyse (notebook 05) sont figés et s’appliqueront à l’export du tableau de bord.")
    a = AB["completion"]
    P(f"**Résultats simulés, rapportés séparément.** Sur {S['n_normal']} campagnes, la complétion passe en moyenne de {pc(a['A'])} (A) à {pc(a['B'])} (B), avec d = {n(a['d_cohen'], 2)}. Le score aux quiz ne change pas (d = {n(AB['quiz']['d_cohen'], 2)}). Avec les agents neutres, le test du critère principal rejette à tort l’égalité dans {ABN['completion']['rejets'].replace('/', ' campagne sur ')}, conforme au seuil de 5 %. Pour les quiz, moins nombreux, ce taux monte à {ABN['quiz']['rejets'].replace('/', ' sur ')} : ce critère secondaire est à lire avec prudence. Avec 12 étudiants par groupe, un test bilatéral à 5 % ne détecte avec 80 % de puissance qu’un effet d’environ d = 1,2 : une absence de significativité sur le terrain ne prouverait pas une absence d’effet.")

    # ------------------------------------------------------------ 5
    titre(1, "5 Carte du Modèle, analyse éthique et conformité Loi 09-08"); titre(2, "5.1 Carte du Modèle (Model Card)")
    P("Le tableau 4 s’adresse à un public non technicien : enseignants, direction pédagogique et étudiants.")
    tableau("Table 4: Carte du Modèle (Model Card) du système de recommandation hybride déployé.", [["Nom & version du modèle", "Boussole SIE, FedSeq + Switching + MMR. Version initiale v0, incrémentée à chaque agrégation fédérée et affichée dans le tableau de bord."],
        ["Usage prévu (public & contexte)", "Suggérer des ressources complémentaires aux étudiants du M2 SIE (TN et TA), en libre choix."], ["Usages hors périmètre / interdits", "Noter, classer, orienter ou sanctionner un étudiant ; détecter le décrochage ; surveiller l’assiduité ; tout usage auprès de mineurs."],
        ["Données d’entraînement & périodes", "Réglages : OULAD 2014J, octobre 2014 à mars 2015. Modèle servi : textes des 64 ressources, puis mises à jour des appareils volontaires. " + (f"Terrain : 31 décembre 2026 et 1er janvier 2027, {T['contributions']} mises à jour fédérées reçues." if OKT else "Aucune donnée de terrain à la date du dépôt.")],
        ["Architecture & patron hybride", "Switching : profil déclaré et popularité si moins de 3 signaux positifs ou plus de 30 jours d’inactivité ; sinon FedSeq dans le navigateur. MMR ensuite (λ = 0,8)."],
        ["Performances clés (offline & online)", f"Offline (OULAD) : nDCG@10 {n(M['nDCG@10'])}, Recall@10 {n(M['Recall@10'])}, ILD {n(M['ILD'], 2)}, couverture {pc(M['Coverage'], 0)}. Online : " + (f"nDCG@10 {n(T['ndcg']['hybride'])} sur {T['n_rangs']} signaux, biaisé par l’exposition ; aucun gain de complétion démontré (p = {n(T['ab']['completion']['p'], 2)})." if OKT and "ndcg" in T else "collecte en cours.")],
        ["Limites connues & biais identifiés", "Thèmes non déclarés presque jamais proposés au départ ; ressources arabes peu nombreuses (11 %) ; ressources nouvelles moins bien servies ; pas de garantie formelle de confidentialité différentielle en service."],
        ["Mesures de mitigation (MMR, XAI, etc.)", "MMR réglable en direct ; explication sous chaque suggestion ; catalogue complet accessible ; suivi des écarts TN/TA ; clics répétés sans complétion exclus des signaux positifs."]], [4.6, 11.6], size=10, entete=False, num=False)
    titre(2, "5.2 Audit des biais, équité et gouvernance des données")
    ex = F["expo"]; eqd = {}
    for e in F["equite"]: eqd.setdefault(e["attribut"], []).append(e["recall"])
    ec = {k: max(v) - min(v) for k, v in eqd.items()}
    P(f"**(1) Popularité et longue traîne.** Sur OULAD, {pc(ex['Hybride + MMR (λ=0,8)'], 0)} des recommandations de l’hybride portent hors des 20 % de ressources les plus populaires, contre {pc(ex['Popularité (cumulée)'], 0)} pour la popularité cumulée et {pc(ex['Popularité récente (7 j)'], 0)} pour la popularité récente, qui suit les nouveautés du calendrier. L’hybride couvre {pc(M['Coverage'], 0)} du catalogue, contre {pc(P7['Coverage'], 0)} pour la popularité récente.")
    xp = S["exposition"]
    P(f"**(2) Bulles de filtres [10].** MMR diversifie à l’intérieur du vivier pertinent, mais ne crée pas d’intérêt nouveau. En simulation, « Langue & LLM », que personne n’avait déclaré mais que deux personas aimaient en secret, n’a reçu que {pc(xp['Langue & LLM'])} des expositions pour 12,5 % du catalogue. Le risque est donc réduit, pas éliminé. L’onglet « Tout le catalogue » offre une sortie ; un créneau de découverte réservé serait le correctif naturel.")
    P(f"**(3) Équité [11].** Les attributs démographiques d’OULAD ont servi à l’audit seulement. L’écart de Recall@10 est de {n(ec['gender'])} selon le genre, {n(ec['disability'])} selon le handicap, {n(ec['highest_education'])} selon le diplôme et {n(ec['age_band'])} selon l’âge ; ce dernier est porté par un groupe de 62 étudiants. Sur la plateforme, on compare TN et TA par la parité statistique (exposition à la longue traîne) et l’égalité des chances (HR@10), ainsi que l’exposition par langue. " + (f"Sur le terrain, la complétion est de {pc(T['equite']['TN']['completion'])} en TN (n = {T['equite']['TN']['n']}) et {pc(T['equite']['TA']['completion'])} en TA (n = {T['equite']['TA']['n']}) ; le HR@10 de l’hybride est de {n(T['equite']['TN']['hr'], 2)} et {n(T['equite']['TA']['hr'], 2)}, sur {T['equite']['TN']['n_rangs']} et {T['equite']['TA']['n_rangs']} signaux. Avec trois étudiants TA, ces écarts sont descriptifs et ne permettent pas de juger l’équité." if OKT else "Ces écarts restent à mesurer : la collecte est en cours."))
    P("**(4) Loi 09-08 [12].** Les principes sont appliqués dans le code :")
    puces(["**Consentement éclairé** : écran préalable, finalité et responsables nommés ; la participation fédérée fait l’objet d’une case distincte, facultative et décochée.", "**Hébergement** : les données du serveur sont stockées hors du Maroc, en Europe de l’Ouest (Railway) ; l’écran de consentement l’indique. Un usage au-delà de ce mini-projet demanderait de vérifier les formalités auprès de la CNDP.", "**Minimisation** : chaque action est scindée en un compteur pseudonyme sans ressource et un événement sans pseudonyme. La base ne permet pas de les relier directement.", "**Pseudonymisation** : identifiant aléatoire, jeton haché, adresses IP absentes de nos journaux.", "**Droits** : consulter, télécharger, réinitialiser et supprimer depuis « Mes données » ; l’effacement serveur est vérifié par un test."])
    P("**Ce que nous ne garantissons pas.** Un serveur malveillant pourrait observer les requêtes à leur arrivée. Les deltas individuels sont visibles en mémoire avant agrégation : l’agrégation sécurisée [18] est démontrée dans le notebook 03, mais n’est pas déployée, car elle exige des appareils connectés simultanément. Le bruit local est faible et n’offre pas de garantie formelle. Enfin, une contribution déjà agrégée ne peut pas être retirée du modèle. Avant un usage au-delà du cours, une déclaration auprès de la CNDP devrait être examinée avec l’établissement.")

    # ------------------------------------------------------------ 6
    titre(1, "6 Conclusion, limites et perspectives")
    P(f"Il est possible de recommander sans base centrale d’historiques, et sans perte de précision par rapport aux méthodes centralisées testées. FedSeq dépasse la meilleure baseline de {pc(ic[0] / P7['nDCG@10'], 0)} en nDCG@10. L’aiguillage protège les nouveaux étudiants, et l’inférence embarquée rend la confidentialité vérifiable dans le navigateur. Le prix apparaît quand on exige une garantie mathématique forte : à cette échelle, elle annule le gain." + (" Enfin, le gain mesuré sur OULAD n’est pas confirmé sur le terrain, où l’effectif reste trop faible pour trancher." if OKT else ""))
    P("**Limites.** OULAD est britannique, anonymisé et dépourvu de texte ; ses résultats ne se transposent pas directement au M2 SIE. Les clients fédérés y sont simulés. " + (TER_OK if OKT else TER_KO) + " L’évaluation en ligne favorise les modèles proches de ceux qui ont choisi les listes affichées. L’historique est lié à un seul navigateur : changer d’appareil le fait perdre.")
    P("**Perspectives pour l’ENT de l’ENS Meknès.** Réserver un créneau de découverte aux thèmes jamais exposés ; enrichir le fonds en arabe ; déployer l’agrégation sécurisée, réaliste avec plusieurs centaines d’appareils ; réévaluer la confidentialité différentielle à cette échelle ; intégrer la plateforme à Moodle ; enfin, mesurer un effet d’apprentissage par un pré-test et un post-test, au-delà de la complétion.")
    titre(1, "Références")
    for i, r in enumerate(["Ricci, F., Rokach, L., & Shapira, B. (Eds.). (2022). *Recommender Systems Handbook* (3e éd.). Springer.", "Urdaneta-Ponte, M. C., Mendez-Zorrilla, A., & Oleagordia-Ruiz, I. (2021). Recommendation systems for education: Systematic review. *Electronics*, 10(14), 1611.", "Koren, Y., Bell, R., & Volinsky, C. (2009). Matrix factorization techniques for recommender systems. *IEEE Computer*, 42(8), 30–37.",
        "Burke, R. (2002). Hybrid recommender systems: Survey and experiments. *User Modeling and User-Adapted Interaction*, 12(4), 331–370.", "He, X. et al. (2017). Neural Collaborative Filtering. *Proceedings of WWW 2017*.", "Vaswani, A. et al. (2017). Attention is All You Need. *Proceedings of NeurIPS 2017*.", "Kang, W.-C., & McAuley, J. (2018). Self-Attentive Sequential Recommendation. *Proceedings of ICDM 2018*.", "Sun, F. et al. (2019). BERT4Rec: Sequential Recommendation with Bidirectional Encoder Representations from Transformer. *Proceedings of CIKM 2019*.",
        "Järvelin, K., & Kekäläinen, J. (2002). Cumulated gain-based evaluation of IR techniques. *ACM TOIS*, 20(4), 422–446.", "Pariser, E. (2011). *The Filter Bubble: What the Internet Is Hiding from You*. Penguin Press.", "Chouldechova, A. (2017). Fair prediction with disparate impact: A study of bias in recidivism prediction instruments. *Big Data*, 5(2), 153–163.", "Royaume du Maroc. (2009). *Loi n° 09-08 relative à la protection des personnes physiques à l’égard du traitement des données à caractère personnel*.",
        "McMahan, B. et al. (2017). Communication-Efficient Learning of Deep Networks from Decentralized Data. *Proceedings of AISTATS 2017*.", "Ammad-ud-din, M. et al. (2019). Federated Collaborative Filtering for Privacy-Preserving Personalized Recommendation System. *arXiv:1901.09888*.", "McMahan, H. B. et al. (2018). Learning Differentially Private Recurrent Language Models. *Proceedings of ICLR 2018*.", "Carbonell, J., & Goldstein, J. (1998). The use of MMR, diversity-based reranking for reordering documents and producing summaries. *Proceedings of SIGIR 1998*.",
        "Kuzilek, J., Hlosta, M., & Zdrahal, Z. (2017). Open University Learning Analytics dataset. *Scientific Data*, 4, 170171.", "Bonawitz, K. et al. (2017). Practical Secure Aggregation for Privacy-Preserving Machine Learning. *Proceedings of ACM CCS 2017*."], 1):
        p = D.add_paragraph(); p.paragraph_format.left_indent = Cm(.9); p.paragraph_format.first_line_indent = Cm(-.9); p.paragraph_format.space_after = Pt(2); runs(p, f"[{i}]\t{r}", size=10); p.paragraph_format.tab_stops.add_tab_stop(Cm(.9))

    # pied de page numéroté, absent de la page de garde (numérotation du gabarit : garde = 0)
    sec.different_first_page_header_footer = True; pt = OxmlElement("w:pgNumType"); pt.set(qn("w:start"), "0"); sec._sectPr.append(pt)
    p = sec.footer.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for t, x in (("begin", None), (None, "PAGE"), ("end", None)):
        r = p.add_run(); e = OxmlElement("w:fldChar" if t else "w:instrText"); (e.set(qn("w:fldCharType"), t) if t else setattr(e, "text", x)); r._r.append(e)
    D.save(sortie)
    return [(int(p.style.name[-1]), p.text) for p in D.paragraphs if p.style.name.startswith("Heading")]


def pdf(f):
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(ICI), str(f)], check=True, capture_output=True, timeout=180); return f.with_suffix(".pdf")


from PIL import Image
im = Image.open(FIG / "capture_admin.png"); im.crop((0, 0, im.width, int(im.height * .445))).save(ICI / "capture_admin_haut.png")
X = ICI / "Rapport_Piste4_ElMoustaid_Mansouri.docx"; tt = construire([(1, "x", 0)] * 18, X)
if shutil.which("soffice") and shutil.which("pdftotext"):
    def numeros():
        pg = [re.sub(r"\s+", "", t) for t in subprocess.run(["pdftotext", str(pdf(X)), "-"], capture_output=True, text=True, check=True).stdout.split("\f")]
        return [(k, t, max(i for i, q in enumerate(pg) if re.sub(r"\s+", "", t) in q)) for k, t in tt], len(pg) - 1
    p1, _ = numeros(); construire(p1, X); p2, nb = numeros()
    if p2 != p1: construire(p2, X); p2, nb = numeros()
    print("pages :", nb)
for nom, i in (("résumé", "Résumé"), ("abstract", "Abstract")):
    ps = [p.text for p in Document(X).paragraphs]; print(nom, len(ps[ps.index(i) + 1].split()), "mots")
