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

## Réduction du problème x86 (essai isolé)

L'instrumentation a observé deux chemins de relance : `int 0x80`, et `0f 05`
(SYSCALL compatibilité i386 sur noyau x86_64). Dans ce second cas la trace
montre les registres attendus après PTRACE_SETREGS, mais le noyau reçoit
l'ancien argument 2 : l'ABI de cette instruction passe cet argument en EBP.
La recette expérimentale `scripts/rebuild-proot-x86.sh` place l'argument 2
en EBP et restaure l'argument 6 à l'arrêt ptrace d'entrée, sans écraser la
pile du guest. Le binaire x86 issu du job expérimental 49040102670 est maintenant intégré à la branche pour vérification, mais reste non validé pour livraison.
Des répétitions Alpine x86 ont réussi, mais la validation multi-appareils et
les appels à six arguments restent à compléter.

Sur Debian, l'essai supplémentaire `--link2symlink` permet d'avancer au-delà
d'un refus de création de liens durs ; il est désormais activé pour l'ABI x86 dans la branche, après des tests instrumentés répétés. L'installation s'est ensuite arrêtée sur les modes de
`/etc/sudoers.d/README`, corrigés dans le bootstrap. Une vérification de
rootfs respectant les liens absolus du guest a aussi été ajoutée et testée.
Ces observations ne suffisent pas à conclure que Debian est fonctionnel.

L'émulateur Android 37 a abandonné l'émulation ARM64 sur hôte x86. Le job ARM
essaie maintenant la version officielle 34.2.2 (archive contrôlée par SHA-256)
et une machine QEMU `virt` ; aucun test ARM réussi n'est encore confirmé. La
compatibilité ARMv7 physique et le code 139 initial restent non démontrés.
