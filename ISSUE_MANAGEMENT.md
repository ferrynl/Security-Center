# Engineering issue management

Every issue has a department prefix, priority, type, status, scope, acceptance criteria, quality gate and evidence section. Use English. Existing GitHub bug/enhancement labels are used; department and priority are visible in the title/body.

Departments: Security & Architecture; Release Engineering; Performance; Applications; Storage & Recovery; Observability; UI & UX; HAOS Integration.

Priorities: P1 release-blocking defects or material security/reliability concerns; P2 planned functional improvements; P3 minor refinements. Critical security incidents take precedence.

Ticket first. Record actual commit and CI evidence. Passing simulated tests is not real HAOS acceptance. Close only after applicable gates pass, or explicitly mark duplicate and link the canonical ticket. Do not assign work or mark tests complete without evidence.
