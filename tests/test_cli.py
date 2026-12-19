from spoken_numbers import speak
from spoken_numbers.cli import main


def test_speaks_text_argument(capsys):
    assert main(["$176,917.50"]) == 0
    assert capsys.readouterr().out == speak("$176,917.50") + "\n"


def test_exact_flag(capsys):
    main(["--exact", "$176,917.50"])
    assert "about" not in capsys.readouterr().out


def test_explain_prints_one_row_per_span(capsys):
    main(["--explain", "COP31 in 1973 cost $192 million"])
    rows = capsys.readouterr().out.strip().splitlines()
    assert rows[0].split("\t") == ["start", "end", "category", "rule", "original", "output"]
    assert [r.split("\t")[2] for r in rows[1:]] == ["identifier", "year", "money"]


def test_file_input(tmp_path, capsys):
    f = tmp_path / "in.txt"
    f.write_text("In 1973.\nUp -2.\n")
    main(["--file", str(f)])
    assert capsys.readouterr().out == "In nineteen seventy-three.\nUp negative two.\n"
