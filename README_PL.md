# P2 Motion Verifier

Robot wykonuje dwa razy ten sam ruch. Oba zapisy enkodera wyglądają wiarygodnie. **Który zapis pochodzi z tego konkretnego przejazdu?** P2 sprawdza, czy drobne różnice w przebiegu prądu silnika widać później w ruchu obciążenia.

![Jedna oś. Napęd mierzy rzeczywisty prąd E, a oddzielny enkoder mierzy ruch obciążenia W. Weryfikator wiąże jeden zapis W z wykonaniem i porównuje go z E.](docs/figures/one-axis.png)

Najpierw program sprawdza na osobnych seriach pomiarów, czy prąd silnika pomaga odróżnić kolejne wykonania tego samego ruchu. Jeśli nie, wstrzymuje ocenę. Przy sprawdzaniu konkretnego przejazdu P2 przyjmuje jeden zapis ruchu. Dopiero wtedy porównuje go z zachowanym zapisem prądu.

Szukam robota albo stanowiska z jedną osią, na którym można jednocześnie rejestrować prąd silnika i niezależnie mierzyć ruch obciążenia. Chcę porównać P2 z metodą, której już używacie. Nie wykazałem jeszcze korzyści na robocie. [Zakres eksperymentu](docs/pilot.md) · [English](README.md)

## Uruchomienie na macOS

Otwórz Terminal w katalogu repozytorium i uruchom poniższe polecenie.

```sh
bash RUN_MAC.command
```

Skrypt uruchamia testy, odtwarza przykład z podziałem ról, przelicza wyniki archiwalne i sprawdza wyniki symulacji. Każde uruchomienie dostaje oddzielny katalog w `outputs`. W pliku `demo/summary.json` pole `qualified_decisions` zawiera końcowe decyzje.

### Przygotowanie środowiska

Jeśli brakuje NumPy, przygotuj środowisko z Pythonem 3.12 i NumPy 2.3.5. Poniższe polecenia tworzą je w katalogu domowym. Dzięki temu repozytorium może znajdować się również na zewnętrznym dysku exFAT.

```sh
python3.12 -m venv "$HOME/.venvs/p2-motion-py312"
"$HOME/.venvs/p2-motion-py312/bin/python" -m pip install -r requirements.txt
bash RUN_MAC.command
```

## Co pokazują wyniki

![Dane sztuczne. Przy istniejącym związku prądu i ruchu program zaakceptował 65 z 72 prawidłowych ruchów i odrzucił 7. Bez związku wstrzymał ocenę we wszystkich 72.](docs/figures/qualification.png)

W symulacji wszystkie 72 ruchy były prawidłowe. P2 zaakceptował 65, a siedem odrzucił. **To siedem fałszywych alarmów.** Kiedy oba sygnały były niezależne, program wstrzymał ocenę we wszystkich 72 przypadkach.

Na stanowisku łożyskowym K001 dołączenie bieżącego prądu zwiększyło błąd prognozy momentu o 4,36%, a zmiany prędkości o 374,13%. Na stanowisku hydraulicznym UCI błąd spadł o 4,75%, jednak przestawienie pomiarów między podobnymi cyklami dało co najmniej tak samo dobry wynik w 847 z 1000 prób. Dlatego kolejną próbę proponuję na osi z rzeczywistym pomiarem prądu momentotwórczego i enkoderem obciążenia.

## Pochodzenie i licencja

Piotr Wyszyński złożył zgłoszenie P.457073 w UPRP 22 września 2026 r. [Tabele i źródła](examples/evidence/README.md)

**Bieżąca kopia.** Użytek niekomercyjny jest bezpłatny na warunkach [licencji na oprogramowanie](LICENSE). Użytek komercyjny wymaga uprzedniego wynegocjowania i podpisania osobnej odpłatnej umowy z Piotrem Wyszyńskim. Ta licencja na oprogramowanie nie udziela praw patentowych.

**Wydanie archiwalne.** Do [v0.7.0](https://github.com/kljnepk/p2-motion-verifier/releases/tag/v0.7.0) dołączono [PolyForm Noncommercial 1.0.0](https://github.com/kljnepk/p2-motion-verifier/blob/v0.7.0/LICENSE), która zawiera postanowienie o licencji patentowej. Sprawdź warunki dołączone do swojej kopii, nawet jeśli wersja programu jest taka sama.

Pytania o współpracę i licencje można przesyłać na [kolejnaepoka@proton.me](mailto:kolejnaepoka@proton.me). Na początek wystarczy opis dostępnych pomiarów bez nagrań i danych poufnych.
