# rEFInd Designer 2.0

Tilpas rEFInds opstartsmenu i Linux Mint uden at åbne en terminal. Vælg et foto, prøv seks indbyggede baggrunde, justér ikonstørrelse og ventetid, og gem et tema til senere brug.

![Eksempel på Fyrreskov med tre systemikoner](example.png)

*Forhåndsvisning med eksempeldata. Den faktiske menu afhænger af din installation.*

## Installation på Linux Mint 22

**[Hent installationspakken](https://github.com/Fupper19/rEFInd-Designer/raw/main/downloads/rEFIndDesigner2.deb)** · [Hent ZIP med dansk vejledning](https://github.com/Fupper19/rEFInd-Designer/raw/main/downloads/rEFIndDesigner2.zip) · [SHA-256](downloads/SHA256SUMS)

1. Luk en eventuel tidligere version. Pak ZIP-filen ud, hvis du valgte den.
2. Dobbeltklik på `rEFIndDesigner2.deb` og vælg Installer eller Opgrader.
3. Åbn **rEFInd Designer** fra Mint-menuen. Klik på **Find rEFInd** og godkend.
4. Vælg en baggrund og klik på **Gem ændringer**. Kontrollér stien i dialogen. Genstart for at se resultatet.

## Før du ændrer opstarten

Du skal allerede have rEFInd installeret. Appen leder i `EFI/refind` og `EFI/BOOT` på FAT-partitioner monteret under `/boot/efi`, `/efi` eller `/boot`. Den registrerer kendte EFI-filer. Andre diske, macOS på APFS og manuelle menupunkter kan mangle.

Behold en startmulighed, som du ved virker. Brug kun opløsninger, som din firmware understøtter. Appen gemmer en oprindelig kopi og op til ti tidligere konfigurationer i `/var/lib/refind-designer/`. Brug **Historik** til at fortryde. Billeder kan blive liggende på EFI-partitionen efter gendannelse.

Læs [den danske vejledning](Guide2.txt) om baggrundsskift, temaer, opstart og gendannelse.

## Test og byg selv

Kildekoden og pakkefilerne ligger i [pkg](pkg). Med Python 3, GTK 3, PyGObject, Pillow, DejaVu og dpkg installeret kan du køre følgende fra projektets rod.

```sh
/usr/bin/python3 -B check.py
dpkg-deb --build --root-owner-group -Zxz pkg refind-designer-local.deb
```

Testen bruger midlertidige filer. Den ændrer ikke din EFI-partition.

Udviklet af Fupper19 i samarbejde med ChatGPT.
