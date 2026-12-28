# Full Preflight Technical Evidence — source qualification

Refs OXY7O/KAORI#4800, #5163, #5186, #5172; kaori-operations#9 and #12.

## Boundary and source identity

The existing `linux.remote_preflight.v1` playbook and facts contract remain
immutable at `db4986b20a0049c1b735669fa672c91e264b5376`. Its facts are
partial evidence only. A future distinct source operation must have a reviewed
manifest and exact blob allowlist, fixed tasks, fixed output schema and an
independent Application admission qualification. It must not be inserted in
the localhost executable manifest. This document is not a runnable operation.

The profile pins Kubespray v2.32.0 at
`9751ea6f63244e433a7a6263d9ecf381e57bb8e9`. The separate technical-v2 profile candidate (not the existing v1)
contains exactly Oracle Linux 9, Ubuntu 24.04 and normalized CentOS Stream 10.
The latter is supported in the pinned upstream README, but actual package
availability, kernel and CRI/CNI qualification still need observation. The
existing profile and facts pins in KAORI cannot be silently replaced.

Exactly three already-registered non-production hosts, one control plane and
two workers, no HA. All inputs originate in the current canonical approved
inventory/provider receipt; no supplied addresses, arbitrary ports, arbitrary
command, arbitrary playbook or arbitrary extra vars. No become, configuration
writes, installation or cluster mutation. Unknown remains non-qualifying.

## Evidence acquisition and qualification matrix

| Review gate | Required basis | Do not infer |
| --- | --- | --- |
| Immutable Git Source | exact reviewed profile and distinct technical collector Git objects | a checked-out branch is reviewed |
| Self-managed target | canonical scope, exact membership and allocation class | fact recap proves allocation |
| Source and EE | signed immutable source, EE and independently verified current worker provenance | tag, image name or mutable source proves provenance |
| Host and privilege | canonical exact host-key and credential reference evidence; read-only authorized identity and separately qualified privilege policy | effective UID, SSH login, or prior manual sudo proves later privilege |
| OS and capacity | fresh normalized distribution/release/manager/kernel/architecture, CPU/RAM and root filesystem capacity against pinned profile | facts-only OS support proves full compatibility |
| Network and CIDRs | canonical pod/service CIDRs, complete observed non-loopback interface prefixes and applicable route destinations on all three hosts; exact intended endpoint membership and fixed profile-derived required-port observations | default route is an occupied subnet; address alone proves prefix; TCP refusal on an uninstalled service proves unreachable host |
| DNS and clock | approved resolver/endpoint resolution observed from required hosts; actual synchronization status and bounded observed clock skew against independent reference | presence of resolver config or local timestamp proves synchronization |
| Topology and CRI/CNI | source-pinned selected runtime/CNI and upstream version support, exact prospective control-plane/etcd assignment, non-HA single-member limitation and endpoint intent; check relevant prerequisites, not a running cluster | expected etcd topology proves actual quorum, or declared runtime proves readiness |

Required ports must be derived from the reviewed exact upstream role/runtime/CNI
profile and canonical endpoints. Existing-host pre-install checks must
distinguish configured service-port availability, network policy/reachability,
and post-install service availability. A nonexistent API/etcd listener on an
unprovisioned host is not a successful health check. No broad subnet or port
scans. If the required observation cannot be made under the approved read-only
scope, record Unknown and keep the corresponding gate blocked rather than
changing host state or silently substituting a less strict check.

## Passive collector source candidate

The separate disabled `linux.remote_preflight.technical.v2` manifest and
fixed one-task playbook introduce bounded passive IPv4 address/prefix, route,
local clock synchronization indication and effective UID observations. The
argument-free module uses only fixed local iproute2 and timedatectl queries
(no shell or become); command output is capped at 64 KiB and 3 seconds per
query, invalid/unavailable data stays Unknown. It emits normalized data as
private worker evidence; do not publish these actual addresses or routes.
An observation is not proof of host membership, network reachability,
independent clock offset, privilege, or source/EE admission. The collector
always reports no full preflight, execution or mutation authorization.
The old facts-only operation and localhost manifest are unchanged.

The source-pinned upstream [Calico documentation](https://github.com/kubernetes-sigs/kubespray/blob/9751ea6f63244e433a7a6263d9ecf381e57bb8e9/docs/CNI/calico.md)
distinguishes VXLAN, IP-in-IP and BGP modes, so a generic TCP probe cannot
qualify every network mode. The separate proposed provisioning source #13
and [upstream sample profile](https://github.com/kubernetes-sigs/kubespray/blob/9751ea6f63244e433a7a6263d9ecf381e57bb8e9/inventory/sample/group_vars/k8s_cluster/k8s-cluster.yml)
specify a candidate containerd/Calico/IPVS topology, not an accepted future
execution permit. Exact port/protocol policy and pre-install prerequisites
must follow independently accepted profile semantics; do not infer a
listening API or etcd service on an unprovisioned node.

Source CI verifies the candidate syntax only, never executes this playbook
on a real host. DNS, selected service-port policy and reachability, identity
and privilege qualification, CRI/CNI/prerequisite observations and signed
current result integration remain required; do not repin Application or
dispatch this incomplete candidate. Once those check semantics are reviewed
against the exact source-owned prospective topology and inventory, qualify the
complete operation as one coherent independently admitted attempt.

## Extended local prerequisite candidate

The distinct disabled `linux.remote_preflight.technical.v3` playbook
retains the exact accepted passive module and adds one fixed, argument-free
prerequisite module. Only bounded local procfs and resolver-file reads are
allowed. Observations are redacted: PID 1 systemd indication, cgroup mode,
active swap count, configured nameserver count, listed kernel capability
indicators, and occupancy of a fixed source-pinned protocol/port set (plus
aggregate TCP NodePort range count). No socket is opened, no host or
resolver is contacted, no module is loaded, no swap or firewall state is
changed, and no raw addresses or process data are returned.

The separate proposed technical policy records the exact upstream
[port table](https://github.com/kubernetes-sigs/kubespray/blob/9751ea6f63244e433a7a6263d9ecf381e57bb8e9/docs/operations/port-requirements.md),
[preinstall validation](https://github.com/kubernetes-sigs/kubespray/blob/9751ea6f63244e433a7a6263d9ecf381e57bb8e9/roles/kubernetes/preinstall/tasks/0040-verify-settings.yml)
and [Calico defaults](https://github.com/kubernetes-sigs/kubespray/blob/9751ea6f63244e433a7a6263d9ecf381e57bb8e9/roles/network_plugin/calico_defaults/defaults/main.yml).
Containerd, IPVS, Calico VXLAN, host etcd and one-member non-HA topology
are prospective source defaults, pending exact review. BGP, Typha, Wireguard,
IPIP and add-on port policies are conditional; never infer blanket access
or scan NodePort ranges. TCP/UDP socket occupancy differs from required
network reachability. A local resolver entry is not successful resolution;
a listed module is not proof of full runtime compatibility, and a missing
loadable module is not automatically unsupported. Active swap is recorded
as potential future Plan impact, never silently removed in preflight.
The candidate records the current kernel's bounded module indexes (1 MiB per index) as
separate observations, so not-yet-loaded built-in or indexed modules are
prospective Plan review items instead of automatic incompatibility. An
index is not proof of successful module loading.

The prospective peer matrix consists only of worker-to-control-plane API
TCP, control-plane-to-worker kubelet TCP, and distinct-host Calico VXLAN
UDP paths. Local service binding and SSH access are separate from these
path requirements. Candidate port availability is not a firewall-policy
readback. Network path evidence must be obtained from independently
qualified scope-specific policy/observations; no temporary listener,
arbitrary firewall change, or broad scan is introduced.

Port/host/DNS path policy, synchronized reference clock, privilege and
prospective topology/CRI/CNI evidence must be separately qualified and
signed. The proposed KAORI clock observation policy uses a 5-second
maximum bound and reference-window width, not a claimed upstream requirement;
the whole independently captured reference interval must satisfy it.
This source manifest does not admit that operation, add grants or activate
X300.

## Canonical Application handoff

The independent producer must bind current request, exact actor/connection,
immutable source/upstream/EE, canonical provider inventory readback/parser,
registry/access/trust fingerprint, bounded attempt and observations together
under the existing signed receipt and canonical JobExecution authority.
Normalize source-owned observations; reject missing, duplicate, stale, changed,
cross-host, extra-field and contradictory records. Keep raw logs and sensitive
host details outside public source and user-visible results. Preserve only
permitted sanitized normalized evidence and correlation fingerprints. A digest
or caller-supplied boolean alone is not attestation.

The full-result contract is distinct from partial facts. Only a fresh
verified result matching all eight technical gates may enter the existing
review-only Plan materializer; the two governance gates stay blocked. A new
failed/in-flight attempt or source/host/access/receipt/EE drift invalidates
current technical evidence. Do not edit historical partial results or revive
prior approval. Plan generation is explicitly non-mutating and does not
request approval or authorize Apply.

## Qualification sequence

1. Exact static profile / upstream gate and negative source tests.
2. Review and pin a disabled separate fixed collector, using nonprivileged
   bounded read-only observations; unsupported observations stay Unknown.
   Source tests verify allowlist, no arbitrary input/privilege/write and
   syntax under the existing pinned toolchain.
3. Isolated native worker fixture verifies actual bounded collection,
   normalized observations, independent receipts, malformed/missing/extra
   evidence, expiration, replay, cleanup and cross-target isolation.
4. Only after exact candidate/source/EE and separate Development operator
   approval: one coordinated read-only live technical-evidence batch.
5. Verify canonical current technical gates and explicitly materialize an
   immutable review-only Plan using existing inventory/currentness authority.
   Separate maker/checker, window, admission and Apply remain outside this
   source work.

No live target data is recorded here. No official admission, grant, worker
transition, source repin, remote run or cluster installation is authorized by
this design.
