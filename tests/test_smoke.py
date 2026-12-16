def test_package_has_version():
    import local_transcribe

    assert local_transcribe.__version__ == "1.0.1"
