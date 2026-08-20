# STM32 CAN Bus Dashboard — Réseau embarqué multi-nœuds

Système embarqué distribué de télémétrie automobile, basé sur cinq nœuds STM32 G474RE Nucleo communiquant sur un bus CAN partagé, avec une passerelle CAN → UART et un dashboard PyQt5 de supervision en temps réel.

Chaque nœud du réseau gère un capteur ou un actionneur spécifique (pression, vitesse, température, débit d'air, tension batterie, éclairage, porte). Une des cartes — la mienne — fait office de **passerelle** : elle écoute l'intégralité du trafic CAN et le retransmet en UART vers le dashboard PC.

Ce dépôt contient mon nœud (**capteur Débit d'air + actionneur Porte Droite + passerelle CAN→UART**) ainsi que le dashboard PyQt5 partagé, développés dans le cadre d'un projet de groupe à 5 personnes (systèmes embarqués).

---

## Fonctionnalités du Dashboard

Le dashboard PyQt5 tourne sur le PC, connecté à la carte passerelle en UART, et affiche :

- **Jauges circulaires** — une par capteur périodique (Pression, Vitesse, Température, Débit d'air, Tension batterie), mises à jour en direct à chaque trame CAN reçue
- **Indicateurs d'événements** — ABS, Vitre Gauche, Vitre Droite, External Light : s'allument brièvement dès qu'une trame CAN correspondante est vue sur le bus, quel que soit le nœud émetteur
- **Contrôle de la Porte Droite** — bouton d'actionnement envoyé du dashboard vers le bus CAN via la passerelle
- **Log des trames** — historique défilant des trames UART reçues/envoyées, avec horodatage, utile pour déboguer sans analyseur CAN externe
- **Sélection du port COM** — choix du port série avant connexion

---

## Démo

![Démo dashboard](docs/assets/screenshots/dashboard_demo.gif)

*Vidéo complète : [dashboard_demo.mp4](docs/assets/demo/dashboard_demo.mp4)*
*Vidéo courte (WhatsApp) : [dashboard_demo_short.mp4](docs/assets/demo/dashboard_demo_short.mp4)*

Le GIF ci-dessus montre le dashboard PyQt5 en fonctionnement réel : jauges qui bougent en direct au fil des trames CAN reçues, indicateurs qui s'allument, contrôle de la Porte Droite.

> Voir la section [Ajouter la vidéo de démo](#ajouter-la-vidéo-de-démo) plus bas pour la méthode recommandée sur GitHub.

---

## Validation — capture PCAN-View

![Capture PCAN-View](docs/assets/screenshots/pcan_view_capture.jpg)

Cette capture d'écran de **PCAN-View** confirme que le bus CAN fonctionne réellement à 250 kbit/s et que toutes les trames attendues circulent bien, indépendamment du firmware/dashboard :

| CAN-ID | Nœud / Grandeur | Observation |
|---|---|---|
| `55Ch` | Amine — Pression | Reçu régulièrement (cycle ≈ 501 ms) |
| `406h` | Yassine — Vitesse | Reçu, cycle irrégulier (≈ 987 ms) |
| `456h` | Souha — Température | Reçu très fréquemment (cycle < 1 ms, forte activité) |
| `390h` | Eya — Débit d'air | Reçu régulièrement (cycle ≈ 500 ms) |
| `790h` | Eya — Porte Droite (actionneur) | Peu fréquent (cycle ≈ 2955 ms) — cohérent avec un événement déclenché à la demande, pas périodique |
| `402h` | Trame supplémentaire observée sur le bus (à documenter selon ton SRS) | Cycle ≈ 10 s |

Cette table permet de prouver, indépendamment du code, que l'arbitrage du bus et le câblage CAN sont corrects avant même de brancher le dashboard.

### Décodage bit à bit — Saleae Logic Pro 8

![Décodage trame CAN Saleae](docs/assets/screenshots/saleae_frame_decode.jpg)

Cette capture (Logic 2 + Saleae Logic Pro 8) montre le décodage complet d'une trame CAN standard sur l'ID `0x55C` (Pression), champ par champ :

- **identifier_field** (52 µs) — l'identifiant `0x55C`
- **control_field** (12 µs) — DLC
- **data_field × 8** — les 8 octets de données, chacun ≈ 32-36 µs
- **crc_field** (56 µs) puis **ack_field** (4 µs)

La mesure de fréquence affichée (**41.667 kHz**, duty cycle 16.67 %) sur un front du signal correspond à **1 bit CAN = 4 µs**, ce qui confirme noir sur blanc le calcul théorique de bit timing (`Prescaler=16, BS1=15TQ, BS2=4TQ` → 250 kbit/s). Deux trames identiques sont visibles à ~500 ms d'intervalle, cohérent avec le cycle de 501 ms observé pour `0x55C` dans PCAN-View ci-dessus.

---

## Schéma du réseau

![Schéma réseau](docs/assets/network_diagram.jpg)

Ce schéma illustre le principe général du réseau CAN multi-nœuds (un membre = une carte = une grandeur envoyée sur le bus, le tout centralisé dans le dashboard). Les ID CAN affichés dans mon README restent ceux du tableau [Répartition des nœuds](#-répartition-des-nœuds) ci-dessus (`0x55C`, `0x406`, `0x456`, `0x390`, `0x790`, `0x500`, `0x501`) — le schéma sert ici à visualiser l'architecture, pas à remplacer la table de référence.

---

## Architecture

### ▸ Vue d'ensemble du réseau

```mermaid
flowchart TB
    Amine["Amine — Pression<br/>0x55C"] --> BUS(("Bus CAN<br/>250 kbit/s"))
    Yassine["Yassine — Vitesse<br/>0x406"] --> BUS
    Souha["Souha — Température<br/>0x456"] --> BUS
    Nour["Nour — Batterie 0x500<br/>Light 0x501"] --> BUS
    Eya["Eya — Débit Air 0x390<br/>Porte 0x790"] --> BUS

    BUS --> GW["Eya — Passerelle<br/>CAN → UART"]
    GW -->|UART 115200| DASH["Dashboard PyQt5 (PC)"]
    DASH -->|commande Porte| GW
```

Contrairement à un réseau où chaque nœud relaie tout le trafic vers son propre dashboard, ici **seule la carte d'Eya** fait passerelle : c'est elle qui écoute tout le bus (filtre Mask `0x0000`, accepte tout) et transmet chaque trame vers l'unique dashboard PC.

### ▸ Détail interne d'un nœud

Chaque STM32 a deux chemins de signal indépendants :
- **Chemin CAN :** le contrôleur bxCAN intégré au STM32 pilote les lignes différentielles CANH/CANL via l'émetteur-récepteur externe, avec terminaisons 120Ω aux deux extrémités du bus.
- **Chemin UART (uniquement sur la carte passerelle) :** l'UART du STM32 est relié au ST-Link intégré, qui expose un port série virtuel (VCP) en USB — c'est ce port que le dashboard utilise pour se connecter. Le nom exact (`COMx` sous Windows, `/dev/ttyACMx` sous Linux) dépend de la machine hôte.

---

## Protocole de communication

### Bus CAN
- Débit : **250 kbit/s**
  Calculé à partir de `Prescaler = 16`, `BS1 = 15 TQ`, `BS2 = 4 TQ`, `SJW = 1 TQ`, horloge à 80 MHz :
  `Baud rate = 80 MHz / (16 × (1 + 15 + 4)) = 250 kbit/s`
  Point d'échantillonnage = 16/20 = 80 %. Réglage identique et obligatoire sur toutes les cartes, sinon erreurs d'ACK.
- Filtre : Mask `0x0000` sur la passerelle (accepte toutes les trames du bus)

### UART (Passerelle ↔ Dashboard)
- 115200 bauds, 8N1
- Trame fixe de 6 octets : `SOF (1o) | CMD (1o) | DATA0-3 (4o)`
- `SOF = 0xA5`
- Même format dans les deux sens (capteurs vers dashboard, commande Porte du dashboard vers passerelle, CMD `0x33`)

### Table des signaux

| Nœud    | Grandeur / actionneur | CAN ID  | CMD UART |
|---------|------------------------|---------|----------|
| Amine   | Pression                | `0x55C` | `0x20`   |
| Yassine | Vitesse                 | `0x406` | `0x21`   |
| Souha   | Température              | `0x456` | `0x22`   |
| Eya     | Débit d'air              | `0x390` | `0x23`   |
| Eya     | Porte Droite (actionneur)| `0x790` | -        |
| Nour    | Tension batterie         | `0x500` | `0x24`   |
| Nour    | External Light (bouton)  | `0x501` | `0x34`   |

---

## Flux de données

**Chemin capteur (périodique)**

```mermaid
flowchart LR
    A["Nœud échantillonne<br/>son capteur"] --> B["HAL_CAN_AddTxMessage()<br/>émet la trame CAN"]
    B --> C["Passerelle Eya reçoit<br/>via filtre Mask 0x0000"]
    C --> D["Mapping CAN ID → CMD<br/>construction trame UART"]
    D --> E["Envoi UART<br/>vers le dashboard"]
    E --> F["Jauge mise à jour<br/>sur le dashboard"]
```

**Chemin commande (Porte Droite)**

```mermaid
flowchart LR
    A["Bouton Porte cliqué<br/>sur le dashboard"] --> B["Trame UART CMD 0x33<br/>vers la passerelle"]
    B --> C["Passerelle décode le CMD"]
    C --> D["HAL_CAN_AddTxMessage()<br/>émet la trame CAN 0x790"]
    D --> E["Nœud Eya (actionneur)<br/>exécute la commande"]
```

---

## Outils utilisés

**Firmware**
- STM32CubeMX — configuration des périphériques et de l'horloge
- STM32CubeIDE — édition, compilation, flash

**Dashboard**
- Python 3, PyQt5, pyserial

**Validation / débogage**
- PEAK PCAN-USB + PCAN-View — surveillance du trafic CAN en direct, confirmation des IDs et des trames sur le bus
- Saleae Logic Pro 8 — décodage bit à bit du signal CAN, vérification du bitrate 250 kbit/s

---

## Structure du dépôt

```
projet-can-stm32-dashboard/
├── docs/
│   ├── SRS_projet.xlsx                # spécifications, mapping CAN ID / CMD
│   └── assets/
│       ├── screenshots/
│       │   └── dashboard_demo.gif     # aperçu animé pour le README
│       └── demo/
│           └── dashboard_demo.mp4     # vidéo complète de démo
├── firmware/
│   ├── Core/Src/main.c                # nœud Eya + passerelle CAN→UART
│   └── Core/Startup/                  # vector table STM32G474xx
└── dashboard/
    └── eya_dashboard.py               # dashboard PyQt5
```

---

## Démarrage

### Firmware
1. Ouvrir le fichier `.ioc` dans STM32CubeMX pour vérifier la configuration des périphériques (optionnel)
2. Ouvrir le projet dans STM32CubeIDE
3. Compiler et flasher la carte cible

### Dashboard
```bash
pip install PyQt5 pyserial
python dashboard/eya_dashboard.py
```
Choisir le port série de la carte passerelle puis cliquer sur **Connecter** :
- **Windows :** la carte apparaît généralement en `COMx` (ex. `COM7`) — vérifier dans le Gestionnaire de périphériques sous "Ports (COM & LPT)"
- **Linux :** généralement `/dev/ttyACMx`
- **macOS :** généralement `/dev/tty.usbmodemXXXX`

---

## Ajouter la vidéo de démo

GitHub ne joue pas bien les fichiers vidéo simplement committés dans le repo (ils s'affichent en lien "Download", pas en lecteur intégré). Deux méthodes fonctionnent :

1. **Recommandé — upload via l'interface web GitHub :**
   Ouvre ton fichier `README.md` sur GitHub en mode édition (icône crayon), puis **glisse-dépose ta vidéo directement dans la zone de texte**. GitHub l'héberge automatiquement et insère un lien du type `https://github.com/<user>/<repo>/assets/.../video.mp4` qui, lui, se lit en ligne dans le README. Colle ce lien à la place de `docs/assets/demo/dashboard_demo.mp4`.

2. **Alternative — GIF animé :**
   Convertis un extrait de ta vidéo en GIF (par ex. avec `ffmpeg` ou un outil en ligne), place-le dans `docs/assets/screenshots/dashboard_demo.gif`, et garde le lien vers la vidéo complète en `.mp4` pour ceux qui veulent la voir en entier (comme dans la section *Démo* ci-dessus). Le GIF s'affiche directement, le `.mp4` reste en téléchargement.

## Équipe

Amine, Yassine, Souha, Nour, Eya.
