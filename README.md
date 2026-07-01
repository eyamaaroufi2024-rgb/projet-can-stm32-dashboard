# Projet CAN Bus - Dashboard STM32

R�seau CAN multi-nœuds à base de cartes STM32 G474RE Nucleo, avec une passerelle CAN vers UART et un dashboard PyQt5 pour visualiser les données en temps réel.

## Description

Plusieurs cartes STM32 communiquent sur un bus CAN partagé, chacune gérant un ou plusieurs capteurs/actionneurs (pression, vitesse, température, débit d'air, tension batterie, éclairage extérieur, porte). Une des cartes fait office de passerelle : elle écoute les trames du bus CAN et les retransmet en UART vers un PC qui exécute un dashboard PyQt5 (jauges, indicateurs d'état, contrôle de la porte).

## Architecture

```
Amine (Pression 0x55C)   Yassine (Vitesse 0x406)   Souha (Temp. 0x456)
Nour (Batterie 0x500, Light 0x501)   Eya (Débit Air 0x390, Porte 0x790 + Gateway)
                    |
              Bus CAN 250 kbit/s
                    |
       Eya (passerelle CAN -> UART)
                    |
              UART 115200
                    |
         Dashboard PyQt5 (PC)
```

## Répartition des nœuds

| Membre   | Grandeur / actionneur         | CAN ID     | CMD UART |
|----------|--------------------------------|------------|----------|
| Amine    | Pression                       | `0x55C`    | `0x20`   |
| Yassine  | Vitesse                        | `0x406`    | `0x21`   |
| Souha    | Température                    | `0x456`    | `0x22`   |
| Eya      | Débit Air                      | `0x390`    | `0x23`   |
| Eya      | Porte Droite (actionneur)      | `0x790`    | -        |
| Nour     | Tension Batterie               | `0x500`    | `0x24`   |
| Nour     | External Light (bouton)        | `0x501`    | `0x34`   |

Eya joue aussi le rôle de passerelle CAN -> UART, elle transmet toutes les trames du bus vers le dashboard.

## Bus CAN

Bus différentiel CANH/CANL, terminaisons 120Ω aux deux extrémités, topologie linéaire.

Configuration bit timing (identique sur toutes les cartes) :

| Paramètre  | Valeur    |
|------------|-----------|
| Prescaler  | 16        |
| BS1        | 15 tq     |
| BS2        | 4 tq      |
| SJW        | 1 tq      |

Avec l'horloge à 80 MHz (config CubeMX du projet) :

```
Baud rate = 80 MHz / (16 x (1 + 15 + 4)) = 250 kbit/s
```

Point d'échantillonnage = 16/20 = 80%.

Ce réglage doit être le même sur toutes les cartes du bus, sinon on a des erreurs d'ACK même avec un câblage correct.

## Protocole UART

Trame de 6 octets : `[SOF] [CMD] [DATA0] [DATA1] [DATA2] [DATA3]`

- SOF = `0xA5`
- CMD = commande mappée depuis le CAN ID reçu
- DATA0-3 = payload

Même format utilisé dans les deux sens (Gateway -> PC pour les capteurs, PC -> Gateway pour la commande de la porte, CMD `0x33`).

## Dashboard PyQt5

- Jauges circulaires (Pression, Vitesse, Température, Débit Air, Batterie)
- Indicateurs d'événements (ABS, Vitres Gauche/Droite, External Light)
- Contrôle de la Porte Droite
- Log des trames reçues avec horodatage
- Sélection du port COM

## Stack

- Firmware : STM32CubeIDE / HAL, STM32G474RE Nucleo, CAN (bxCAN), UART
- Dashboard : Python 3, PyQt5, pyserial

## Structure du repo

```
firmware/
  Core/Src/main.c        Nœud Eya + passerelle CAN->UART
  Core/Startup/          Vector table STM32G474xx
dashboard/
  eya_dashboard.py        Dashboard PyQt5
README.md
```

## Points de debug utiles

- Filtre CAN en mode Mask "accepte tout" sur la passerelle (`FilterMaskIdHigh/Low = 0x0000`). Sans filtre actif, aucune trame n'est reçue.
- Pour tester une carte seule sans les autres nœuds branchés : mode `CAN_MODE_LOOPBACK`, ou envoi direct en UART dans le `while(1)` pour valider le firmware indépendamment du bus.
- Arbitrage du bus : en cas d'émission simultanée, l'ID le plus faible gagne, l'autre nœud retente automatiquement, pas de perte de données.
- Toujours vérifier que le mapping CAN ID -> CMD UART de la passerelle correspond à ce qu'attend le dashboard (`cmd_id` dans `_on_frame()`), et que les CAN ID transmis par chaque nœud correspondent au SRS de l'équipe.

## Utilisation

1. Flasher chaque carte avec le firmware de son nœud
2. Câbler le bus CAN (CANH/CANL communs, terminaisons 120Ω)
3. Relier la carte passerelle (Eya) au PC en USB
4. Lancer le dashboard :
```
python eya_dashboard.py
```
5. Choisir le port COM et cliquer sur Connecter

## Équipe

Amine, Yassine, Souha, Nour, Eya.
