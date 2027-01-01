#!/usr/bin/env python3
"""tools/test-build-product.py: which product checkout tools/build.py reads, and when it refuses one.

    python3 tools/test-build-product.py        prints 'test-build-product: ok', exit 0

The site documents the PUBLIC product. With no --repo and no OMK_WEB_PRODUCT the build reads the clean clone of
github.com/peconi/omarkable at ~/src/omarkable-public/omarkable (PUBLIC_PRODUCT), never the development checkout
beside this one, and that clone (or the one OMK_WEB_PRODUCT names) must sit on the RELEASE_PIN tag: a missing,
older, newer or edited clone stops the build with the command that fixes it. --repo PATH is taken as given. Without
GitHub's API the release number comes from the public remote's tags (release_remote()): never a private origin.
Every case runs in a scratch HOME with small stand-in clones (git only, no network).
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile

WEB = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
FAILS = []


def case(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f": {detail}"))
    if not ok:
        FAILS.append(name)


def git(path, *args):
    subprocess.run(["git", "-C", path, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
                   check=True, capture_output=True, text=True)


def stand_in(path, tags_first=(), tags_head=(), extra_commit=False):
    """A small git checkout: one commit carrying tags_first, then (extra_commit) a second commit carrying tags_head."""
    os.makedirs(os.path.join(path, "docs"))
    with open(os.path.join(path, "docs", "commands.json"), "w") as f:
        f.write("{}\n")
    git(path, "init", "-q", "-b", "main")
    git(path, "add", "docs/commands.json")
    git(path, "commit", "-q", "-m", "first")
    for t in tags_first:
        git(path, "tag", t)
    if extra_commit:
        with open(os.path.join(path, "docs", "commands.json"), "w") as f:
            f.write("{\"groups\": []}\n")
        git(path, "commit", "-q", "-a", "-m", "second")
    for t in tags_head:
        git(path, "tag", t)
    return path


def refusal(build, argv, env):
    """The SystemExit text of build.product_repo(argv, env), or None when it returns."""
    try:
        build.product_repo(argv, env)
    except SystemExit as e:
        return str(e.code)
    return None


def main():
    home = tempfile.mkdtemp(prefix="omk-test-build-product.")
    try:
        os.environ["HOME"] = home
        spec = importlib.util.spec_from_file_location("omk_site_build", os.path.join(WEB, "tools", "build.py"))
        assert spec and spec.loader
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        want = os.path.join(home, "src", "omarkable-public", "omarkable")
        pin = getattr(build, "RELEASE_PIN", "v1.0.1")

        got = getattr(build, "PUBLIC_PRODUCT", None)
        case("the default product is ~/src/omarkable-public/omarkable", got == want, f"PUBLIC_PRODUCT is {got!r}")
        if not hasattr(build, "product_repo"):
            case("build.product_repo() exists", False, "tools/build.py has no product_repo()")
        else:
            msg = refusal(build, [], {})
            case("a missing public clone stops the build with the clone command",
                 msg is not None and "missing" in msg and want in msg and "git clone https://github.com/peconi/omarkable" in msg,
                 repr(msg))
            case("--repo PATH is taken as given (no clone needed)",
                 build.product_repo(["--repo", "/nowhere/repo"], {}) == "/nowhere/repo")

            stand_in(want, tags_first=(pin,))
            case("a clean clone on RELEASE_PIN is the default", build.product_repo([], {}) == want)

            with open(os.path.join(want, "docs", "commands.json"), "a") as f:
                f.write("edited\n")
            msg = refusal(build, [], {})
            case("an edited clone is refused", msg is not None and "local changes" in msg, repr(msg))
            git(want, "checkout", "-q", "--", "docs/commands.json")

            old = stand_in(os.path.join(home, "old"), tags_first=("v1.0.855",))
            msg = refusal(build, [], {"OMK_WEB_PRODUCT": old})
            case("OMK_WEB_PRODUCT names the clone, and one older than RELEASE_PIN is refused with the fast-forward",
                 msg is not None and old in msg and pin in msg and "pull --ff-only" in msg, repr(msg))

            behind = stand_in(os.path.join(home, "behind"), tags_head=(pin,), extra_commit=True)
            git(behind, "checkout", "-q", "--detach", "HEAD~1")
            msg = refusal(build, [], {"OMK_WEB_PRODUCT": behind})
            case("a clone behind the RELEASE_PIN tag is refused with the fast-forward",
                 msg is not None and "not on RELEASE_PIN" in msg and "pull --ff-only" in msg, repr(msg))

            ahead = stand_in(os.path.join(home, "ahead"), tags_first=(pin,), extra_commit=True)
            msg = refusal(build, [], {"OMK_WEB_PRODUCT": ahead})
            case("a clone past RELEASE_PIN is refused and names the pin bump",
                 msg is not None and "past RELEASE_PIN" in msg and "RELEASE_PIN" in msg, repr(msg))

            msg = refusal(build, ["--repo"], {})
            case("--repo with no path is refused", msg is not None and "needs a path" in msg, repr(msg))

            # the release fallback (gh api unreachable) reads the public remote's tags: 'public' in the development
            # checkout, 'origin' in the public clone, never a private origin
            rr = getattr(build, "release_remote", None)
            case("build.release_remote() exists", rr is not None, "tools/build.py has no release_remote()")
            if rr is not None:
                git(want, "remote", "add", "origin", "https://github.com/peconi/omarkable.git")
                case("the public clone's release tags come from its origin", rr(want) == "origin", repr(rr(want)))
                dev = stand_in(os.path.join(home, "dev"))
                git(dev, "remote", "add", "origin", "https://github.com/peconi/omarkable-private.git")
                case("a private origin is never read for the release", rr(dev) is None, repr(rr(dev)))
                git(dev, "remote", "add", "public", "https://github.com/peconi/omarkable.git")
                case("a development checkout's 'public' remote is read for the release", rr(dev) == "public", repr(rr(dev)))

            other = stand_in(os.path.join(home, "other"), tags_first=(pin,))
            case("OMK_WEB_PRODUCT on RELEASE_PIN is used over the default",
                 build.product_repo([], {"OMK_WEB_PRODUCT": other}) == other)
            shutil.rmtree(want)

        # the command line: no --repo, no OMK_WEB_PRODUCT, no clone: the build stops before it builds anything
        env = {k: v for k, v in os.environ.items() if k != "OMK_WEB_PRODUCT"}
        env["HOME"] = home
        r = subprocess.run([sys.executable, os.path.join(WEB, "tools", "build.py"), "--check"], cwd=WEB, env=env,
                           capture_output=True, text=True, timeout=120)
        case("build.py --check with no public clone exits 1 and says where to clone it",
             r.returncode == 1 and want in r.stderr and "git clone" in r.stderr,
             f"rc {r.returncode}: {(r.stderr or r.stdout).strip()[-200:]!r}")
    finally:
        shutil.rmtree(home, ignore_errors=True)
    if FAILS:
        print(f"test-build-product: {len(FAILS)} failed")
        sys.exit(1)
    print("test-build-product: ok")


if __name__ == "__main__":
    main()
