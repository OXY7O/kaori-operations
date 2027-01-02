# Self-managed Kubernetes — versioned support profile

Authority: OXY7O/KAORI#4800 / OXY7O/kaori-operations#5.

First profile: `profiles/kubespray-v2.32.0-pilot.json` records official Kubespray tag v2.32.0, resolved Git commit `9751ea6f63244e433a7a6263d9ecf381e57bb8e9`, Kubernetes 1.36 default minor, Ansible 12.3.0 and ansible-core >=2.19,<2.20 compatibility for an intentionally narrow disposable, **non-HA, non-production existing-host** pilot.

The separate `profiles/kubespray-v2.32.0-technical-v2.json` technical profile candidate follows the
[pinned upstream support matrix](https://github.com/kubernetes-sigs/kubespray/blob/9751ea6f63244e433a7a6263d9ecf381e57bb8e9/README.md#supported-linux-distributions).
KAORI's existing normalized identity is `CentOSStream` release `10` (native
distribution CentOS, release Stream). The facts-only candidate's existing
dnf/dnf5 qualification does not establish full Kubespray compatibility.
The existing v1 compatibility profile and its provisioning candidate remain
unchanged. This adds a technical-review candidate only, not executable
operations, other CentOS/RHEL releases, or official support. Separate
review of the exact new Git revision and Application pin, the signed EE,
all required technical observations, and canonical Plan materialization
is still required.

This profile is not a runnable playbook, private inventory, approved Plan, credential reference or approved execution environment digest. `execution_enabled=false` and `mutation_authorized=false` are mandatory. It deliberately cannot execute `cluster.yml` or any other upstream playbook. Upstream requirements and target OS support must be independently qualified in a separately approved Kubespray execution environment.

```bash
python3 -m unittest discover -s tests -v
python3 - <<'PY'
from pathlib import Path
from automation.kubespray_profile import qualify_static_profile
print(qualify_static_profile(Path.cwd()))
PY
```

When KAORI implements a real provider plan, it must pin this repository's approved commit SHA and the upstream Kubespray commit, validate a private authorized host inventory, resolve credentials outside public Git, collect real provider preflight evidence, require RBAC and independent approval, and prove Kubernetes health by API read-back. No Kubernetes creation, patching, upgrade or certificate rotation is authorized by this file.

## Proposed first provisioning source (#12)

The separate `profiles/kubespray-v2.32.0-provision-candidate.json` declares
the reviewed upstream commit's proposed installation entrypoint and six
exact Git blob identities. The proposed pilot uses the pinned upstream
defaults: Kubernetes 1.36.4 (first amd64 checksum entry), containerd,
Calico, IPVS, host etcd, one control plane and two workers, and no automatic
local kubeconfig export. These defaults are a candidate, not a final operator
choice for HA, CNI replacement, or production. CentOS Stream eligibility
requires the separate upstream and downstream source qualification.

`qualify_provisioning_candidate` in the existing source policy module
validates only this fixed non-executable manifest; the existing unit suite
rejects alternatives and enablement. The blob list is a review aid, not a
substitute for the entire exact Git tree, independent EE provenance and
dependency audit. Neither this manifest nor its validator executes
`cluster.yml`, creates private inventory or provides credentials.
No application repin, remote execution or mutation is authorized. KAORI
#4801 must independently admit the full source, measured runtime,
target scope, plan, maker/checker and post-run Kubernetes API verification.
