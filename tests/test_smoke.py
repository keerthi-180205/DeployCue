import deploycue


def test_package_imports_and_has_version():
    assert deploycue.__version__ == "0.1.0"
