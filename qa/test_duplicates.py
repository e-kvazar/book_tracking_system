from conftest import uniq

MSG = {"detail": "This book is already on your shelf."}


def test_exact_duplicate_409(make_book):
    t = uniq()
    assert make_book(title=t, author="Frank Herbert").status_code == 201
    r = make_book(title=t, author="Frank Herbert")
    assert r.status_code == 409
    assert r.json() == MSG


def test_case_and_space_duplicate_409(make_book):
    t = uniq("Dune")
    assert make_book(title=t, author="Frank Herbert").status_code == 201
    r = make_book(title=f"  {t.upper()} ", author=" frank HERBERT  ")
    assert r.status_code == 409
    assert r.json() == MSG


def test_same_title_different_author_201(make_book):
    t = uniq()
    assert make_book(title=t, author="Author One").status_code == 201
    assert make_book(title=t, author="Author Two").status_code == 201


def test_duplicate_allowed_after_delete(client, make_book):
    t = uniq()
    first = make_book(title=t).json()
    assert client.delete(f"/books/{first['id']}").status_code == 204
    assert make_book(title=t).status_code == 201
