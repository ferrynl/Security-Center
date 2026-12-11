# Candidate installation

Candidate images are published only after the native acceptance and vulnerability gate passes on each architecture. Tags use the full source commit SHA. They are not stable releases.

For a real HAOS test, use a separate test add-on repository with the standalone config, setting version to candidate-<full commit SHA> and image to ghcr.io/ferrynl/security-center-pro-{arch}. Verify both candidate images exist and can be pulled anonymously before installation. Never build on the HAOS host. Do not copy the candidate into the stable store.

Record the results in HAOS_ACCEPTANCE.md or issue #3, including image digests. Stable promotion must copy those tested digests, not rebuild the image. No stable promotion before real HAOS acceptance.
