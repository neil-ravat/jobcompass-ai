"""Record all image advisories; fail on any HIGH/CRITICAL finding, including unfixed."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform', choices=['linux/amd64', 'linux/arm64'], default='linux/amd64')
    args = parser.parse_args()
    arch = args.platform.split('/')[1]
    reports = Path('data/ci/reports')
    reports.mkdir(parents=True, exist_ok=True)
    summary = {}
    blocked = False
    for name, image in [('application', f'jobcompass-ci-app:{arch}'), ('postgresql', f'jobcompass-ci-db:{arch}')]:
        output = reports / f'trivy-{name}-{arch}.json'
        subprocess.run(['data/ci/tools/trivy', 'image', '--platform', args.platform, '--image-src', 'docker', '--scanners', 'vuln', '--no-progress',
                        '--cache-dir', 'data/ci/trivy-cache', '--timeout', '10m', '--format', 'json',
                        '--output', str(output), image], check=True)
        data = json.loads(output.read_text())
        actual = data.get('Metadata', {}).get('ImageConfig', {}).get('architecture')
        if actual != arch or not data.get('Results'):
            raise RuntimeError(f'{name}: scanner did not confirm the requested image/platform')
        findings = [v for result in data['Results'] for v in result.get('Vulnerabilities', [])]
        severities = dict(Counter(v['Severity'] for v in findings))
        summary[name] = {'image': image, 'image_id': data['Metadata'].get('ImageID'), 'platform': args.platform, 'severities': severities,
                         'distinct_advisories': len({v['VulnerabilityID'] for v in findings}),
                         'distinct_high_critical': len({v['VulnerabilityID'] for v in findings if v['Severity'] in ('HIGH', 'CRITICAL')}),
                         'findings': [{'id': v['VulnerabilityID'], 'package': v['PkgName'],
                                       'installed': v['InstalledVersion'], 'fixed': v.get('FixedVersion', ''),
                                       'severity': v['Severity']} for v in findings]}
        blocked |= bool(severities.get('HIGH', 0) + severities.get('CRITICAL', 0))
    (reports / f'image-summary-{arch}.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({name: value['severities'] for name, value in summary.items()}))
    if blocked:
        raise SystemExit('Image security gate failed: HIGH/CRITICAL advisories require remediation or explicit review')


if __name__ == '__main__':
    main()
