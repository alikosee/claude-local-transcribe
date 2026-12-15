def test_package_has_version():
    import local_transcribe

    assert local_transcribe.__version__ == "0.1.0"
