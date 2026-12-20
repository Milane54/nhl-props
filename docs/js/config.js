/* Réglages du site (rien de secret ici).
   PROXY : adresse du relais Cloudflare qui donne accès à l'API NHL en direct (voir worker/GUIDE.md).
   Vide = relais pas encore installé : les pages affichent les données du robot (data.json). */
const PROXY = 'https://nhl-proxy.pezeril4.workers.dev';
