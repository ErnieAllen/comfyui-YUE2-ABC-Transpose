import { app } from "../../scripts/app.js";

app.registerExtension({
    name: "YUE2.AbcAudit",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== "YuE2AbcAudit") return;
        const created = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            created?.apply(this, arguments);
            const output = document.createElement("textarea");
            output.readOnly = true;
            output.placeholder = "Queue once to list numbered problems. Put those numbers in fixes (use -2 if the later verse/chorus is the good one) and queue again.";
            output.setAttribute("aria-label", "YuE2 ABC audit report");
            Object.assign(output.style, {
                width: "100%",
                height: "100%",
                resize: "none",
                boxSizing: "border-box",
                fontFamily: "monospace",
                fontSize: "12px",
                padding: "8px",
            });
            const widget = this.addDOMWidget("audit_report", "customtext", output, { serialize: false });
            widget.computeSize = () => [this.size[0], 220];
            this.yue2AuditReport = output;
        };
        const executed = nodeType.prototype.onExecuted;
        nodeType.prototype.onExecuted = function (message) {
            executed?.apply(this, arguments);
            if (this.yue2AuditReport && message.text) {
                this.yue2AuditReport.value = message.text.join("\n");
            }
        };
    },
});
