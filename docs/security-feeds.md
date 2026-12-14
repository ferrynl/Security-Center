# Security Center Pro evidence feeds

Pro uses no feeds by default. An administrator with access to the private
Pro data directory can provision /data/security-center/feeds.json alongside
ca.pem, client.pem and client.key (dedicated read-only client identity,
readable only by UID 10001). Never reuse an app or Supervisor credential.
Use an isolated CA and distinct DNS identities controlled by the respective
operators. Each server must require the Pro client certificate and permit
only GET for the designated slug. No redirect, configurable path or port.

Example configuration with placeholder names:

    {"local_ha_seo":{"report":"checks.example.org","observer":"inventory.example.org",
      "publisher":"releases.example.org","image":"ghcr.io/ferrynl/example"}}

Use the exact Supervisor slug. Configure report and/or the observer,
publisher and image group. Up to 16 apps, 16 KiB configuration, 512 KiB
per JSON response. Pro polls after each 60-second pause. Delete an entry
to opt out on the next poll. Configured report feeds override imports,
including on failure. Remove saved imports separately before disabling a feed.

* GET /v1/{slug}/report returns the schema 1 app export with an additional
  top-level slug. Include app, app_version, exported_at (ISO with offset)
  and local_checks (key and status). Pro derives scope and remediation,
  discards unknown fields and expires reports after seven days.
* GET /v1/{slug}/installed returns slug, version, architecture (amd64 or
  aarch64), image, digest (sha256: followed by 64 lowercase hex characters)
  and observed_at (Unix seconds, maximum age five minutes). The independent
  site observer must read the deployed platform manifest digest from trusted
  runtime inventory. Never infer it from a tag, app report or release file.
* GET /v1/{slug}/scan returns the publisher's immutable release record.
  Scan the exact platform digest at release time and serve the output of
  python tools/publish_scan_evidence.py --image IMAGE trivy.json VERSION SHA ARCH DIGEST scan.json
  with Content-Type application/json. SHA is the full release commit.
  Publish only after validating the scan input against the release. Refresh
  scans within 30 days. Do not regenerate timestamps from old reports.

The client trusts the configured operators and CA. Separate host names
alone cannot prove organizational independence. Servers, certificate
issuance and physical HAOS inventory are external deployment dependencies.
No Docker socket or new host permissions are required by Pro.

On a trusted Docker test host, run the observer outside the Pro container:

    python tools/observe_docker_installation.py CONTAINER SLUG VERSION IMAGE_REPOSITORY

Use the version from the app inventory and the repository without a tag.
The observer uses the running container's image ID instead of resolving
its tag. For this test use a directly published single-platform manifest.
An index digest needs independent resolution to its platform manifest
before publication. Run the observer separately from the publisher and
serve fresh observations only through the authenticated observer feed.

## Acceptance on HAOS

The repository includes a read-only HTTPS server for a single role. Use
a separate deployment and certificate for each role. Put only normalized,
shareable JSON in the directory served by that endpoint. For example:

    python tools/serve_security_feed.py report /path/to/reports --certificate server.pem --key server.key --client-ca pro-client-ca.pem

Use the exact slug as the filename followed by .json. The app must create
and refresh that file with its own local checks. The server requires client
certificates from the configured CA, which should issue only dedicated Pro
identities. To revoke access, replace the trusted client CA and restart the
server. Use --bind to select the intended network interface when deploying.

Record build, platform, date and redacted results. Verify ingress and export,
a matching report and scan, version change, expired evidence, denied client
certificate and recovery. Confirm a mismatched digest hides totals and fixes.
Restart Pro and compare hourly history and storage status. Check that the
export contains no keys, endpoints or unrecognized report fields.
