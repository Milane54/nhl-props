# Installer le relais Cloudflare (gratuit, environ 10 minutes)

**À quoi ça sert.** L'API de la NHL refuse d'être lue directement par un navigateur depuis un autre site. Le relais est un petit programme hébergé gratuitement chez Cloudflare. Ton site lui demande les scores, il les récupère auprès de la NHL et les renvoie avec l'autorisation pour `milane54.github.io`.

**Ce qu'il ne fait pas.** Il ne stocke rien, ne demande aucune clé et n'accepte que la lecture. Il ne relaie que l'API NHL, et seul ton site peut s'en servir depuis un navigateur.

**Coût :** gratuit. Le plan gratuit de Cloudflare autorise 100 000 requêtes par jour, et le site en utilise quelques centaines.

> Cloudflare renomme parfois ses menus. Si un libellé ne correspond pas exactement, cherche le plus proche (« Workers », « Compute », « Créer »). Tu ne dois **jamais** me donner de mot de passe ni de clé : seulement l'adresse finale du relais, qui est publique.

## Étape 1 : créer un compte Cloudflare
1. Va sur https://dash.cloudflare.com/sign-up.
2. Inscris-toi avec ton e-mail et un mot de passe. Confirme ensuite l'e-mail reçu.
3. Si Cloudflare te propose d'« ajouter un site » ou un domaine, **ignore** : on n'en a pas besoin.

## Étape 2 : créer le Worker
1. Dans le menu de gauche, clique sur **Workers & Pages**. Selon les versions, le menu s'appelle aussi **Compute (Workers)**.
2. Clique sur **Create**, puis sur le modèle **Hello World** (« Start with Hello World! »).
3. Nom du worker : tape `nhl-proxy`.
4. Si Cloudflare te demande de choisir un sous-domaine `workers.dev`, choisis un nom simple (par exemple ton pseudo). Il fera partie de l'adresse.
5. Clique sur **Deploy**. Un « Hello World » est maintenant en ligne.

## Étape 3 : mettre le code du relais
1. Sur la page du worker, clique sur **Edit code**. Un éditeur s'ouvre, avec un fichier `worker.js` à gauche.
2. Ouvre le code du relais dans un autre onglet : https://github.com/Milane54/nhl-props/blob/main/worker/worker.js, puis clique sur l'icône **Copy raw file** (deux carrés), en haut à droite du code.
3. Reviens dans l'éditeur Cloudflare. Sélectionne tout le contenu de `worker.js` (Ctrl+A, ou ⌘+A sur Mac) et colle (Ctrl+V, ou ⌘+V) pour le remplacer.
4. Clique sur **Deploy** (en haut à droite), puis confirme.

## Étape 4 : vérifier que ça marche
1. Repère l'adresse du worker, affichée en haut de sa page. Elle ressemble à `https://nhl-proxy.TON-SOUS-DOMAINE.workers.dev`.
2. Dans ton navigateur, ouvre cette adresse en ajoutant `/v1/score/now` à la fin, par exemple `https://nhl-proxy.TON-SOUS-DOMAINE.workers.dev/v1/score/now`.
3. **Ça marche** si tu vois une longue page de texte qui commence par `{"prevDate":` ou `{"currentDate":`. Ce sont les matchs du jour au format brut.
4. **Ça ne marche pas** si :
   - tu vois `Hello World!` : le code n'a pas été remplacé ou pas redéployé. Refais l'étape 3 ;
   - tu vois `{"erreur":"adresse non relayée"}` : il manque `/v1/` dans l'adresse.

## Étape 5 : me donner l'adresse
Envoie-moi l'adresse du worker, **sans** `/v1/score/now`, par exemple `https://nhl-proxy.TON-SOUS-DOMAINE.workers.dev`. Ce n'est pas un secret.

Je la mettrai dans `docs/js/config.js`. Ensuite :
- la page Matchs affichera « En direct » en haut, au lieu de « Source : robot » ;
- les scores se mettront à jour tout seuls toutes les 30 s pendant les matchs.

## En cas de souci plus tard
- **Le site affiche « Le direct est indisponible ».** Le relais ou l'API NHL ne répond pas. Le site montre alors les scores du robot et réessaie tout seul : rien à faire, sauf si ça dure plusieurs jours.
- **Pour voir l'activité du relais :** sur la page du worker, l'onglet **Metrics** montre le nombre de requêtes et d'erreurs.
- **Pour l'arrêter :** sur la page du worker, **Settings**, puis **Delete**. Le site repasse alors automatiquement sur les données du robot.
