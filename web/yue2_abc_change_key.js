import { app } from "../../scripts/app.js";

app.registerExtension({
    name: "YUE2.AbcChangeKey",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== "YuE2AbcChangeKey") return;
        const executed = nodeType.prototype.onExecuted;
        nodeType.prototype.onExecuted = function (message) {
            executed?.apply(this, arguments);
            const detected = message.detected_key?.[0];
            if (!detected) return;
            const widget = this.widgets?.find((w) => w.name === "to_key");
            if (!widget) return;
            if (widget.value === "(keep current)") {
                widget.value = detected;
            }
        };
    },
});
