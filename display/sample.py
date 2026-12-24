"""Made-up meetings: writes sample.png (overlaps), sample-next.png and sample-free.png."""
from test_display import at, ev
import screen
E1 = [ev(at(9, 30), at(10), "Stand-up"), ev(at(14), at(15, 30), "Reunió de planificació"), ev(at(14, 30), at(15), "School call", "personal"),
      ev(at(15), at(16), "Budget review"), ev(at(18, 30), at(21), "Dinner", "personal"), ev(at(17), at(17, 30), "One to one")]
screen.render(sorted(E1, key=lambda e: e.start), at(14, 10), at(14, 8), ["Festa major"]).save("sample.png")
E2 = [ev(at(14, 30), at(15), "Seguiment")._replace(place="Google Meet"), ev(at(16), at(16, 45), "Dentista", "personal")._replace(place="Carrer Major 12")]
screen.render(E2, at(12, 50), at(12, 48)).save("sample-next.png")
screen.render(E2, at(18), at(18), [], E2[0]).save("sample-free.png")
