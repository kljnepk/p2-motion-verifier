# P2 Motion Verifier

Robot wykonuje dwa razy ten sam ruch. Oba zapisy enkodera wyglądają wiarygodnie. **Który zapis pochodzi z tego konkretnego przejazdu?** P2 sprawdza, czy drobne różnice rzeczywistego prądu silnika pozostawiły mierzalny ślad w późniejszym ruchu obciążenia.

![Jedna oś. Napęd mierzy rzeczywisty prąd E, a oddzielny enkoder mierzy ruch obciążenia W. Weryfikator wiąże jeden zapis W z wykonaniem i porównuje go z E.](docs/figures/one-axis.png)

Program zachowuje prąd wewnątrz weryfikatora do chwili, w której zapis ruchu jest już ustalony. Model może dopuścić pomiar dopiero wtedy, gdy w osobnych sesjach potwierdzi, że prąd pomaga rozpoznać właściwe wykonanie w danych warunkach.

**Zapraszam do wspólnej próby zespoły, które mają robota lub stanowisko jednoosiowe i mogą równocześnie rejestrować rzeczywisty prąd silnika oraz niezależny pomiar ruchu obciążenia.** [Zakres eksperymentu](docs/pilot.md) · [English](README.md)

## Uruchomienie na iMacu

Otwórz Terminal w katalogu repozytorium i uruchom poniższe polecenie.

```sh
bash RUN_MAC.command
```

Skrypt uruchamia testy, odtwarza przykład z podziałem ról, przelicza wyniki archiwalne i sprawdza wyniki symulacji. Każde uruchomienie dostaje oddzielny katalog w `outputs`. W pliku `demo/summary.json` pole `qualified_decisions` zawiera końcowe decyzje.

Jeżeli na Macu brakuje odpowiedniego NumPy, możesz jednorazowo przygotować środowisko na dysku systemowym. To działa również wtedy, gdy repozytorium znajduje się na zewnętrznym dysku exFAT. Potrzebny jest Python 3.12, a przy pierwszej instalacji zależności także dostęp do pakietu NumPy.

```sh
python3.12 -m venv "$HOME/.venvs/p2-motion-py312"
"$HOME/.venvs/p2-motion-py312/bin/python" -m pip install -r requirements.txt
bash RUN_MAC.command
```

## Co pokazują wyniki

![Dane sztuczne. Przy istniejącym związku prądu i ruchu program zaakceptował 65 z 72 prawidłowych ruchów i odrzucił 7. Bez związku wstrzymał ocenę we wszystkich 72.](docs/figures/qualification.png)

Na stanowisku łożyskowym K001 dołączenie bieżącego prądu zwiększyło błąd prognozy momentu o 4,36%, a zmiany prędkości o 374,13%. Na stanowisku hydraulicznym UCI błąd spadł o 4,75%, jednak przestawienie pomiarów między podobnymi cyklami dało co najmniej tak samo dobry wynik w 847 z 1000 prób. Dlatego kolejną próbę proponujemy na osi z rzeczywistym pomiarem prądu momentotwórczego i enkoderem obciążenia.

Wersja badawcza 0.7.0. Zgłoszenie UPRP P.457073 z 22.09.2026 r. Użytek niekomercyjny jest bezpłatny na warunkach licencji na oprogramowanie. Użytek komercyjny wymaga uprzedniego wynegocjowania i podpisania osobnej odpłatnej umowy z Piotrem Wyszyńskim. Licencja na oprogramowanie nie udziela praw patentowych. Wcześniejsze wydania zachowują swoje warunki. [Kontakt](https://github.com/kljnepk) [Tabele i źródła](examples/evidence/README.md) · [Licencja](LICENSE)
