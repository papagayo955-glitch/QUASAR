"""Reasoning exercises. The analysis is shown only after an attempt."""

from typing import NamedTuple


class Fallacy(NamedTuple):
    key: str
    text_en: str
    text_fr: str
    answer: str
    why_en: str
    why_fr: str


class Argument(NamedTuple):
    key: str
    concepts: tuple[str, ...]
    title_en: str
    title_fr: str
    passage_en: str
    passage_fr: str
    hints_en: tuple[str, ...]
    hints_fr: tuple[str, ...]
    premises_en: tuple[str, ...]
    premises_fr: tuple[str, ...]
    conclusion_en: str
    conclusion_fr: str
    weak_en: str
    weak_fr: str


FALLACIES: dict[str, tuple[str, str]] = {
    "ad_hominem": ("Attack on the person", "Attaque contre la personne"), "straw_man": ("Distorting the opposing view", "Déformation de la thèse adverse"),
    "false_dilemma": ("False choice between two options", "Faux dilemme"), "post_hoc": ("After it, therefore because of it", "Après cela, donc à cause de cela"),
    "circular": ("Circular reasoning", "Raisonnement circulaire"), "slippery": ("Unsupported chain of consequences", "Pente glissante"),
    "authority": ("Misplaced authority", "Autorité mal placée"), "hasty": ("Generalising from too few cases", "Généralisation hâtive"),
    "nature": ("Natural, therefore good", "Naturel, donc bon"), "popularity": ("Everyone thinks so", "Tout le monde le pense"), "none": ("No fallacy", "Aucun sophisme"),
}

F, A = Fallacy, Argument
ITEMS: list[Fallacy] = [
    F("f1", "Crime fell after the new mayor was elected, so the mayor's policy works.", "La délinquance a baissé après l'élection de la maire, donc sa politique fonctionne.", "post_hoc", "Order in time is not enough. Did crime also fall in towns with no new mayor?", "L'ordre dans le temps ne suffit pas. La baisse a-t-elle aussi eu lieu dans des villes sans nouvelle maire ?"),
    F("f2", "You cannot take her climate argument seriously: she flies to conferences.", "On ne peut prendre au sérieux son argument sur le climat : elle prend l'avion pour ses conférences.", "ad_hominem", "Her conduct may be inconsistent, but the argument stands or falls on its evidence.", "Sa conduite est peut-être incohérente, mais l'argument se juge sur ses preuves."),
    F("f3", "Either we accept total surveillance or we give in to terrorists.", "Soit nous acceptons la surveillance totale, soit nous cédons aux terroristes.", "false_dilemma", "There are many policies between the two.", "Il existe bien des politiques entre les deux."),
    F("f4", "He wants rent rules, so he thinks owners should have no rights at all.", "Il veut encadrer les loyers : il pense donc que les propriétaires n'ont aucun droit.", "straw_man", "The reply attacks a stronger claim than the one made.", "La réponse vise une thèse plus forte que celle avancée."),
    F("f5", "This book is reliable because it says so itself, and a reliable book would not lie.", "Ce livre est fiable parce qu'il le dit, et un livre fiable ne mentirait pas.", "circular", "The conclusion is used to support itself.", "La conclusion sert à se soutenir elle-même."),
    F("f6", "If pupils may use calculators, they will soon be unable to count, and then to think.", "Si les élèves utilisent la calculatrice, ils ne sauront bientôt plus compter, puis plus penser.", "slippery", "Each step needs its own evidence, and none is given.", "Chaque étape demande sa propre preuve, et aucune n'est donnée."),
    F("f7", "A famous physicist says this diet works, so it does.", "Un grand physicien dit que ce régime fonctionne, donc il fonctionne.", "authority", "Expertise in one field does not carry over to another.", "La compétence dans un domaine ne se transfère pas à un autre."),
    F("f8", "My two colleagues from that city are rude. People there are rude.", "Mes deux collègues de cette ville sont impolis. Les gens y sont impolis.", "hasty", "Two people cannot represent a city.", "Deux personnes ne représentent pas une ville."),
    F("f9", "This remedy is better because it is natural.", "Ce remède est meilleur parce qu'il est naturel.", "nature", "Many natural things are harmful, and many useful ones are not natural.", "Bien des choses naturelles sont nocives, et bien des choses utiles ne le sont pas."),
    F("f10", "The trial compared two randomly assigned groups of 4,000 people. Fewer fell ill in the vaccinated group. So the vaccine probably reduces illness.", "L'essai a comparé deux groupes de 4 000 personnes tirés au sort. Il y a eu moins de malades dans le groupe vacciné. Le vaccin réduit donc probablement la maladie.", "none", "Random assignment rules out most other explanations, and the conclusion is stated as probable.", "Le tirage au sort écarte la plupart des autres explications, et la conclusion reste probable."),
    F("f11", "Most people believe in destiny, so there must be something in it.", "La plupart des gens croient au destin, il doit donc y avoir du vrai.", "popularity", "Widespread belief needs explaining, but it is not evidence that the belief is true.", "Une croyance répandue s'explique, mais ne prouve pas sa vérité."),
]
ARGUMENTS: list[Argument] = [
    A("a_induction", ("induction", "hume"), "Will the sun rise tomorrow?", "Le soleil se lèvera-t-il demain ?", "Every past day has had a sunrise, so tomorrow will too. When asked why the past should guide us about the future, we reply that it always has.", "Chaque jour passé a eu son lever de soleil, donc demain aussi. Et si l'on demande pourquoi le passé nous renseigne sur le futur, on répond qu'il l'a toujours fait.",
      ("What does the reply rely on?", "Could you give that reply to someone who doubts the future will resemble the past?"), ("Sur quoi la réponse s'appuie-t-elle ?", "Pourriez-vous l'opposer à quelqu'un qui doute que le futur ressemble au passé ?"),
      ("The future has resembled the past so far.", "What has held so far will go on holding."), ("Jusqu'ici, le futur a ressemblé au passé.", "Ce qui a tenu jusqu'ici tiendra encore."), "So the future will resemble the past.", "Donc le futur ressemblera au passé.",
      "The second premise is the conclusion in other words. Hume's point is that our habit of expecting has a cause but not this kind of proof.", "La seconde prémisse est la conclusion sous une autre forme. Selon Hume, notre habitude d'attendre a une cause, mais pas ce genre de preuve."),
    A("a_blame", ("determinism", "free_will", "compatibilism"), "No one is to blame", "Personne n'est coupable", "Every act has causes that reach back before we were born. We do not control what happened before we were born. So we control none of our acts, and blame is always unfair.", "Tout acte a des causes antérieures à notre naissance. Nous ne contrôlons pas ce qui précède notre naissance. Nous ne contrôlons donc aucun de nos actes, et tout reproche est injuste.",
      ("There are two conclusions. What links them?", "Does lacking control over a cause mean lacking control over its effect?"), ("Il y a deux conclusions. Qu'est-ce qui les relie ?", "Ne pas contrôler une cause, est-ce ne pas contrôler son effet ?"),
      ("Every act is fully caused by events before our birth.", "We do not control events before our birth.", "If we do not control the causes, we do not control the act.", "Blame is fair only where there is control."), ("Tout acte est entièrement causé par des événements antérieurs à notre naissance.", "Nous ne contrôlons pas ces événements.", "Qui ne contrôle pas les causes ne contrôle pas l'acte.", "Un reproche n'est juste que là où il y a contrôle."), "Blame is always unfair.", "Tout reproche est injuste.",
      "The third premise is unstated and disputed. Compatibilists say control means acting on one's own reasons, whatever caused them.", "La troisième prémisse est tacite et contestée. Pour les compatibilistes, contrôler, c'est agir selon ses propres raisons, quelle qu'en soit la cause."),
    A("a_culture", ("moral_relativism", "is_ought"), "Different customs", "D'autres coutumes", "Societies disagree deeply about right and wrong. So there is no moral truth, and nobody should judge another culture.", "Les sociétés sont en profond désaccord sur le bien et le mal. Il n'y a donc pas de vérité morale, et nul ne doit juger une autre culture.",
      ("Do people disagree about things that have a true answer?", "Is 'nobody should judge' itself a moral claim?"), ("Est-on parfois en désaccord sur des questions qui ont une vraie réponse ?", "« Nul ne doit juger » n'est-il pas un jugement moral ?"),
      ("Societies disagree about morality.", "Where there is deep disagreement there is no truth.", "Without moral truth, judging others is wrong."), ("Les sociétés divergent sur la morale.", "Là où le désaccord est profond, il n'y a pas de vérité.", "Sans vérité morale, juger autrui est mal."), "Nobody should judge another culture.", "Nul ne doit juger une autre culture.",
      "Disagreement does not show there is no answer. And the conclusion states a universal moral rule, which the argument has just ruled out.", "Le désaccord ne prouve pas l'absence de réponse. Et la conclusion pose une règle morale universelle, que l'argument vient d'exclure."),
    A("a_red", ("consciousness", "physicalism"), "The scientist and the colour red", "La savante et le rouge", "A scientist raised in black and white learns every physical fact about colour. Leaving, she sees a red apple and learns what red looks like. So not every fact is a physical fact.", "Une savante élevée en noir et blanc apprend tous les faits physiques sur la couleur. En sortant, elle voit une pomme rouge et apprend à quoi ressemble le rouge. Tous les faits ne sont donc pas physiques.",
      ("Does she learn a new fact, or gain something else?", "Can one fact be known in two ways?"), ("Apprend-elle un fait nouveau, ou acquiert-elle autre chose ?", "Peut-on connaître un même fait de deux façons ?"),
      ("Before leaving she knew every physical fact about colour.", "On leaving she learned something.", "What she learned is a fact."), ("Avant de sortir, elle connaissait tous les faits physiques sur la couleur.", "En sortant, elle a appris quelque chose.", "Ce qu'elle a appris est un fait."), "Some facts are not physical.", "Certains faits ne sont pas physiques.",
      "The third premise carries the weight. She may have gained an ability to recognise red, or met an old fact in a new way.", "Tout repose sur la troisième prémisse. Elle a pu acquérir une capacité à reconnaître le rouge, ou rencontrer autrement un fait connu."),
    A("a_consent", ("legitimacy", "social_contract", "locke"), "You agreed by staying", "Rester, c'est consentir", "You use the country's roads and could leave if you wished. By staying you have agreed to its laws, so you must obey them.", "Vous utilisez les routes du pays et pourriez partir. En restant, vous avez accepté ses lois : vous devez donc leur obéir.",
      ("What makes an agreement binding between two people?", "What would refusing look like here?"), ("Qu'est-ce qui rend un accord obligatoire entre deux personnes ?", "À quoi ressemblerait un refus ?"),
      ("You benefit from the country and could leave.", "Staying when one could leave is consent.", "Consent creates a duty to obey."), ("Vous profitez du pays et pourriez partir.", "Rester quand on peut partir, c'est consentir.", "Consentir crée un devoir d'obéir."), "You have a duty to obey the laws.", "Vous devez obéir aux lois.",
      "Consent needs a real option to refuse. Leaving is costly, and other countries make the same demand.", "Consentir suppose de pouvoir refuser. Partir coûte cher, et les autres pays exigent la même chose."),
    A("a_absurd", ("absurd", "meaning", "camus"), "Nothing lasts", "Rien ne dure", "In a million years nothing we do now will matter. So nothing we do now matters.", "Dans un million d'années, rien de ce que nous faisons n'aura d'importance. Donc rien de ce que nous faisons n'en a.",
      ("Matter to whom, and when?", "Turn it around: does what happens in a million years matter now?"), ("De l'importance pour qui, et quand ?", "Retournez l'argument : ce qui se passera dans un million d'années importe-t-il aujourd'hui ?"),
      ("Nothing we do now will matter in a million years.", "Only what matters forever matters at all."), ("Rien de ce que nous faisons n'aura d'importance dans un million d'années.", "Seul compte ce qui compte pour toujours."), "Nothing we do now matters.", "Rien de ce que nous faisons n'a d'importance.",
      "The second premise is hidden and needs its own defence. A pain does not have to last forever to be bad now.", "La seconde prémisse est cachée et demande à être défendue. Une douleur n'a pas besoin de durer toujours pour être un mal maintenant."),
    A("a_refute", ("falsifiability", "paradigm", "popper", "kuhn"), "One black swan", "Un cygne noir", "A theory that makes a false prediction is refuted. In the nineteenth century Uranus did not follow the path predicted by Newton's theory. So Newton's theory should have been dropped at once.", "Une théorie qui prédit faux est réfutée. Au XIXe siècle, Uranus ne suivait pas la trajectoire prévue par la théorie de Newton. Il fallait donc l'abandonner aussitôt.",
      ("What besides the theory went into the prediction?", "What did astronomers find when they looked for another cause?"), ("Qu'est-ce qui, outre la théorie, entrait dans la prédiction ?", "Qu'ont trouvé les astronomes en cherchant une autre cause ?"),
      ("A false prediction refutes the theory that made it.", "Newton's theory predicted the wrong path for Uranus."), ("Une prédiction fausse réfute la théorie qui la fait.", "La théorie de Newton prédisait mal la trajectoire d'Uranus."), "Newton's theory should have been dropped.", "Il fallait abandonner la théorie de Newton.",
      "The prediction also assumed that no unknown planet was near. That assumption was the false one, and the search led to Neptune.", "La prédiction supposait aussi qu'aucune planète inconnue n'était proche. C'est cette hypothèse qui était fausse, et la recherche a mené à Neptune."),
    A("a_equal", ("justice", "equality", "libertarianism", "rawls"), "The famous player", "Le joueur célèbre", "Start from any distribution you think fair. A million people each freely give a coin to watch a player. The player is now rich. Since everyone acted freely from a fair start, the result is fair and taxing it is not.", "Partez de la répartition que vous jugez juste. Un million de personnes donnent librement une pièce pour voir un joueur. Il est devenu riche. Chacun ayant agi librement depuis un départ juste, le résultat est juste et le taxer ne l'est pas.",
      ("Were the coins theirs without conditions?", "Are people outside the exchange affected?"), ("Les pièces leur appartenaient-elles sans condition ?", "Des tiers sont-ils touchés par l'échange ?"),
      ("The starting distribution is fair.", "Free exchanges preserve fairness.", "People own their shares without conditions such as tax."), ("La répartition de départ est juste.", "Les échanges libres préservent la justice.", "Chacun possède sa part sans condition, comme l'impôt."), "Taxing the result is unfair.", "Taxer le résultat est injuste.",
      "The third premise is what the two sides dispute. If fair shares already come with a duty to pay tax, the exchange does not remove it.", "C'est la troisième prémisse qui est en litige. Si les parts justes comportent déjà un devoir fiscal, l'échange ne l'efface pas."),
]
BY_KEY = {x.key: x for x in [*ITEMS, *ARGUMENTS]}
