"""Runs the terminal's own punksupdate() against pages built by main.py."""
import ast, pathlib, types
import main
src = (pathlib.Path(__file__).parent.parent / "terminal_micropython.py").read_text()
fn = [n for n in ast.parse(src).body if getattr(n, "name", "") == "punksupdate"]
def device(page):
    sent = []
    env = dict(time=lambda: 5000, sendserial=sent.append, punksrequest="",
               urequests=types.SimpleNamespace(get=lambda u: types.SimpleNamespace(text=page)))
    exec(compile(ast.Module(fn, []), "device", "exec"), env)
    env["punksupdate"](0)
    return sent
page, errs = main.build_page("")
print("live:", page.strip(), errs, device(page))
assert not errs and len(device(page)) == 2
old = "punksfloor:20 ETH punkslast:21.1 ETH\n"
def boom(): raise OSError("down")
boom.__name__ = "boom"
real = main.get_floor, main.get_last_sale
main.get_floor, main.get_last_sale = boom, lambda: 31.4
assert main.build_page(old)[0] == "punksfloor:20 ETH punkslast:31.4 ETH\n"
main.get_floor, main.get_last_sale = lambda: 100.0, lambda: None
assert main.build_page(old)[0] == "punksfloor:100 ETH punkslast:21.1 ETH\n"
assert device(main.build_page(old)[0]) == ["PNKF100 ETH", "PNKL21.1 ETH"]
main.get_floor = boom
try: main.build_page(""); raise SystemExit("should have failed")
except RuntimeError: pass
print("all passed")
