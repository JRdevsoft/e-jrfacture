import { Component, onWillStart, proxy } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";

export class EjrfAiAssistant extends Component {
    static template = "ejrf_ai.Assistant";

    setup() {
        this.rpc = rpc;
        this.state = proxy({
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
            if (result.result) {
                this.state.messages.push({role: "assistant", text: this.formatResult(result.result)});
            }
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
        const workspace = document.querySelector('[data-ejrf-record-model]');
        return workspace ? {
            record_model: workspace.dataset.ejrfRecordModel,
            record_id: Number(workspace.dataset.ejrfRecordId),
        } : {};
    }

    formatResult(result) {
        if (Array.isArray(result)) {
            return result.length ? result.map(item => `${item.name || item.partner_name || 'Resultado'}${item.pending !== undefined ? ': pendiente ' + item.pending.toFixed(2) : ''}`).join('\n') : 'No hay resultados.';
        }
        if (result.company_name) {
            return `Ventas de hoy: ${result.sales_today}. Cotizaciones pendientes: ${result.pending_quotes}.`;
        }
        return result.name ? `${result.name}${result.id ? ' (número ' + result.id + ')' : ''}` : 'Consulta realizada.';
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
            if (result.result) {
                this.state.messages.push({role: "assistant", text: this.formatResult(result.result)});
            }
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

    async cancelConfirmation() {
        if (!this.state.confirmation || this.state.processing) return;
        this.state.processing = true;
        try {
            await this.rpc("/ejrf_ai/cancel", {token: this.state.confirmation.token});
            this.state.confirmation = false;
        } catch {
            this.state.messages.push({role: "assistant", text: "No pudimos cancelar la operación. Inténtalo nuevamente."});
        } finally {
            this.state.processing = false;
        }
    }
}

registry.category("systray").add("ejrf_ai_assistant", {
    Component: EjrfAiAssistant,
});
