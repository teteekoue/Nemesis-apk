# Diagnostic PRoot 32 bits — branche React

## État

Ne pas considérer la compatibilité 32 bits comme acquise. Le test instrumenté
`Runtime32InstrumentedTest` installe réellement la distribution et vérifie
Python, Node, npm, git et sudo. Il s'exécute sur une image Android 8.1 x86 ;
un essai Alpine a réussi, plusieurs autres échouent dès l'auto-test. Debian a
échoué pendant l'installation des paquets avec `Bad address` sur cet émulateur.
L'émulateur n'est ni le Chromebook ni le téléphone cible.

Le test ARM compile un APK pour `armeabi-v7a` et tente de l'exécuter sur une
image arm64 d'Android 8.1 avec processus 32 bits. L'image 32 bits native n'est
plus disponible dans le SDK Google. La validation sur Android ARMv7 physique
reste indispensable ; le démarrage, la prise en charge du processus 32 bits
et le résultat de l'essai ARM émulé restent à confirmer.

## Trace x86 observée

Trace capturée sur l'émulateur Android 8.1 x86, racine Alpine, reproduction
`echo diagnostic > nemesis-debug && chmod 0644 nemesis-debug` :

```text
seccomp SIGSYS: chmod(0xff965ef0, 0x1a4, ...) = 0xf
sysenter start: fchmodat(0xffffff9c, 0x1a4, 0x1a4, ...)
sysenter end: void(... 0x1a4, ...) = 0xfffffff2
chmod: nemesis-debug: Bad address
```

Le pointeur de chemin (`0xff965ef0`) ne se retrouve pas comme argument de
chemin du `fchmodat` relancé : celui-ci reçoit `0x1a4` (0644). C'est un indice
précis de corruption/permutation d'arguments pendant la réécriture SIGSYS,
pas une preuve que toute erreur EFAULT ou le SIGSEGV ARM a la même cause.
Le binaire natif embarqué est précompilé et stripé. L'archive des sources du
même numéro de version est incluse, mais la correspondance bit à bit avec le
binaire n'a pas été établie. Auditer les différences, reconstruire de manière
reproductible et tester le correctif réel avant de modifier les binaires.

Le journal de vérification ARM inclut des marqueurs distincts sudo, Python et
Node. Les erreurs ne sont pas ignorées et une installation échouée n'est pas
signalée comme terminée. Les fichiers de staging sont conservés.
