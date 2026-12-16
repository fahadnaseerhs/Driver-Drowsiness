# Team G2-D1 — Driver Drowsiness Monitoring

Section/Group: **Gp 2**, project **Driver Drowsiness Monitoring**, team code **G2-D1**.
Source: `Semester_Project_Topic_Sub_Group_Allocations_Section_A_B.pdf`, rows 75–85.

## Sub-group allocation

| Sub-group | Module | Members (NUST ID) | Folder |
|---|---|---|---|
| SG-1 | Driver Face & Landmark Detection **+ Embedded Deployment & Integration** | Muhammad Hassan (466391), Abdul Wahid (464775) | `module_sg1/`, `embedded_sg6/` |
| SG-2 | Eye State & Blink Analysis | Anss Ahmad (457506), Abdul Sammi Khan (455712) | `module_sg2/` |
| SG-3 | Yawn & Facial-Cue Analysis | Shaheer Asghar (456020), Huzyepha Javaid (467746) | `module_sg3/` |
| SG-4 | Temporal Behaviour Analysis | Rija Shah (459631), Muhammad Hamza Jehangir (481329) | `module_sg4/` |
| SG-5 | Drowsiness Decision & Alert Logic | Eman Rana (472195), Fahad Naseer (403897), Syed Muhammad Dawar Raza Zaidi (459305) | `module_sg5/` |

G2-D1 has no SG-6 pair. The SG-6 tasks (Jetson environment, camera, integration,
profiling and real-time alert) are performed by **SG-1**, using the `embedded_sg6/`
folder. Every sub-group still makes its own module run on the Jetson (guide §3.4).

## Roles

| Role | Person |
|---|---|
| Technical Team Lead / Coordinator | Shaheer Asghar |
| Repository owner / maintainer | Fahad Naseer (`fahadnaseerhs`) |
| Embedded deployment & integration | SG-1 |

## Working practice

- **Weekly sync:** interface status, blockers, integration readiness, Jetson constraints.
- **Module status** in each module README and pull request:
  🟢 GREEN on track · 🟡 AMBER at risk · 🔴 RED blocking integration (escalate the same day to the Team Lead).
- **Contributions:** both members of a pair commit to their module and can explain all of it.
  Git history is evidence of individual contribution (guide §4.4).
- Branches, pull requests and commit messages: see [`CONTRIBUTING.md`](../CONTRIBUTING.md).
