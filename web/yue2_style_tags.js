import { app } from "../../scripts/app.js";

app.registerExtension({
    name: "YUE2.StyleTags",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== "YuE2StyleTags") return;
        const created = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            created?.apply(this, arguments);
            const output = document.createElement("textarea");
            output.readOnly = true;
            output.placeholder = "Queue to preview the assembled style line.";
            output.setAttribute("aria-label", "YuE2 style line");
            Object.assign(output.style, {
                width: "100%",
                height: "100%",
                resize: "none",
                boxSizing: "border-box",
                fontFamily: "monospace",
                fontSize: "12px",
                padding: "8px",
            });
            const widget = this.addDOMWidget("style_preview", "customtext", output, { serialize: false });
            widget.computeSize = () => [this.size[0], 72];
            this.yue2StylePreview = output;
        };
        const executed = nodeType.prototype.onExecuted;
        nodeType.prototype.onExecuted = function (message) {
            executed?.apply(this, arguments);
            if (this.yue2StylePreview && message.text) {
                this.yue2StylePreview.value = message.text.join("\n");
            }
        };
    },
});
