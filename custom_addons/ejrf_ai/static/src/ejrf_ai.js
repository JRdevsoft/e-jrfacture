import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class EjrfAiAssistant extends Component {
    static template = "ejrf_ai.Assistant";

    setup() {
        this.rpc = useService("rpc");
        this.state = useState({
            open: false,
            processing: false,
            conversationId: false,
            message: "",
            confirmation: false,
            status: "",
            messages: [
                {role: "assistant", text: "Hola. Puedo ayudarte a buscar o crear información de tu negocio."},
            ],
        });
        onWillStart(async () => {
            try {
                const status = await this.rpc("/ejrf_ai/status", {});
                this.state.status = status.status;
            } catch {
                this.state.status = "NOT_CONFIGURED";
            }
        });
    }

    toggle() {
        this.state.open = !this.state.open;
    }

    close() {
        this.state.open = false;
    }

    async sendSuggestion(event) {
        const text = event.currentTarget.dataset.ejrfSuggestion;
        await this.send(text);
    }

    async send(text) {
        const message = (text || this.state.message || "").trim();
        if (!message || this.state.processing) {
            return;
        }
        this.state.messages.push({role: "user", text: message});
        this.state.message = "";
        this.state.processing = true;
        try {
            const result = await this.rpc("/ejrf_ai/chat", {
                message,
                conversation_id: this.state.conversationId,
                context: this.getScreenContext(),
            });
            this.state.conversationId = result.conversation_id || this.state.conversationId;
            this.state.status = result.status || this.state.status;
            this.state.messages.push({role: "assistant", text: result.reply});
            this.state.confirmation = result.confirmation || false;
        } catch {
            this.state.messages.push({
                role: "assistant",
                text: "El asistente no está disponible en este momento.",
            });
        } finally {
            this.state.processing = false;
        }
    }

    getScreenContext() {
        const action = window.location.hash || "";
        return action.includes("ejrf") ? {record_model: "", record_id: 0} : {};
    }

    async confirm() {
        if (!this.state.confirmation || this.state.processing) {
            return;
        }
        this.state.processing = true;
        try {
            const result = await this.rpc("/ejrf_ai/confirm", {
                token: this.state.confirmation.token,
            });
            this.state.confirmation = false;
            this.state.messages.push({
                role: "assistant",
                text: result.status === "OK" ? "Operación realizada." : "No pudimos realizar la operación.",
            });
        } catch (error) {
            this.state.confirmation = false;
            this.state.messages.push({
                role: "assistant",
                text: "La confirmación no pudo completarse.",
            });
        } finally {
            this.state.processing = false;
        }
    }

    cancelConfirmation() {
        this.state.confirmation = false;
    }
}

registry.category("systray").add("ejrf_ai_assistant", {
    Component: EjrfAiAssistant,
});
