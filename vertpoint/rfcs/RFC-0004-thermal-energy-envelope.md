# RFC-0004: Closed-Loop Thermal Throttling & Energy Scaling

- **Status:** Draft
- **Protocol:** vertpoint
- **Scope:** Telemetry accounting ($E_{\text{write}}$, $E_{\text{render}}$) and closed-loop thermal feedback.

---

## 1. Energy Accounting Model

Per-tick energy expenditure is decomposed into two primary terms:

$$E_{\text{tick}} = N_{\text{writes}} \cdot E_{\text{write}} + N_{\text{active}} \cdot E_{\text{render}}(\Phi)$$

- $E_{\text{write}}$: Energy cost of crystallizing a new vertex or updating a Z-phase register.
- $E_{\text{render}}(\Phi)$: Energy cost of maintaining diffractive pixel states and downstream observer rendering at fidelity $\Phi$.

---

## 2. Closed-Loop Thermal Governor

To prevent facial/temple discomfort on smart glasses, skin-contact temperature $T$ governs $\lambda$ automatically:

1. **Nominal Zone ($T < T_{\text{knee}}$):** $\lambda$ tracks user or application target $\lambda_{\text{req}}$.
2. **Throttling Zone ($T_{\text{knee}} \le T < T_{\text{crit}}$):** $\lambda$ ramps linearly toward $1.0$, raising $\tau_{\text{on}}(\lambda)$, accelerating decay $\gamma(\lambda)$, and shrinking vertex capacity $n(\lambda)$.
3. **Critical Zone ($T \ge T_{\text{crit}}$):** $\lambda = 1.0$; diffractive E-Ink pixels freeze in bistable pass-through mode and all non-essential register writes halt until passive cooling restores $T < T_{\text{knee}}$.
