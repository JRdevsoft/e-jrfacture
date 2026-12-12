import { Component, onWillStart, proxy } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const MAX_LOGO_SIZE = 4 * 1024 * 1024;
const ALLOWED_LOGO_TYPES = new Set(["image/png", "image/jpeg", "image/webp"]);

export class EjrfMain extends Component {
    static template = "ejrf_ui.Main";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = proxy({
            loading: true,
            saving: false,
            error: "",
            onboardingCompleted: false,
            canConfigure: false,
            companyId: false,
            companyName: "",
            businessTypes: [],
            capabilityOptions: [],
            step: 0,
            metrics: [],
            recentActivity: [],
            profile: {
                trade_name: "",
                description: "",
                tagline: "",
                whatsapp: "",
                business_type: "",
                capabilities: {},
                primary_color: "#2457D6",
                secondary_color: "#0D9488",
                primary_contrast: "#FFFFFF",
                has_custom_logo: false,
                logo_data: "",
                logo_preview: "",
            },
        });

        onWillStart(() => this.load());
    }

    get themeStyle() {
        return [
            `--ejrf-primary: ${this.state.profile.primary_color || "#2457D6"}`,
            `--ejrf-secondary: ${this.state.profile.secondary_color || "#0D9488"}`,
            `--ejrf-primary-contrast: ${this.state.profile.primary_contrast || "#FFFFFF"}`,
        ].join(";");
    }

    get greeting() {
        const hour = new Date().getHours();
        if (hour < 12) {
            return _t("Buenos días");
        }
        return hour < 19 ? _t("Buenas tardes") : _t("Buenas noches");
    }

    get businessTypeLabel() {
        const businessType = this.state.businessTypes.find(
            (item) => item.key === this.state.profile.business_type
        );
        return businessType ? businessType.label : _t("Tu negocio");
    }

    get canContinue() {
        if (this.state.step === 1) {
            return Boolean(this.state.profile.business_type);
        }
        if (this.state.step === 3) {
            return Boolean(this.state.profile.trade_name.trim());
        }
        return true;
    }

    get futureRecommendations() {
        const recommendations = [
            ["fast_sales", _t("Venta rápida")],
            ["quotations", _t("Cotizaciones")],
            ["orders", _t("Pedidos")],
            ["credit_sales", _t("Ventas a crédito")],
            ["inventory", _t("Inventario")],
            ["online_catalog", _t("Catálogo en línea")],
            ["online_sales", _t("Ventas en línea")],
            ["multiple_branches", _t("Sucursales")],
        ];
        return recommendations
            .filter(([key]) => this.state.profile.capabilities[key])
            .map(([, label]) => label);
    }

    async load() {
        this.state.loading = true;
        this.state.error = "";
        try {
            const data = await this.orm.call("res.company", "ejrf_get_onboarding_state", []);
            this.applyProfileState(data);
            if (data.onboarding_completed) {
                const dashboard = await this.orm.call(
                    "res.company",
                    "ejrf_get_dashboard_data",
                    []
                );
                this.state.metrics = dashboard.metrics;
                this.state.recentActivity = dashboard.recent_activity;
            }
        } catch (error) {
            console.error("Could not load the e-JRfacture workspace.", error);
            this.state.error = _t("No pudimos cargar tu espacio. Inténtalo nuevamente.");
        } finally {
            this.state.loading = false;
        }
    }

    applyProfileState(data) {
        this.state.companyId = data.company_id;
        this.state.companyName = data.company_name;
        this.state.onboardingCompleted = data.onboarding_completed;
        this.state.canConfigure = data.can_configure;
        this.state.businessTypes = data.business_types;
        this.state.capabilityOptions = data.capability_options;
        this.state.profile = {
            ...this.state.profile,
            ...data.profile,
            logo_data: "",
            logo_preview: "",
        };
    }

    selectBusinessType(key) {
        this.state.profile.business_type = key;
    }

    toggleCapability(key, selected) {
        this.state.profile.capabilities[key] = selected;
    }

    async onLogoChange(event) {
        const input = event.target;
        const file = input.files && input.files[0];
        this.state.error = "";
        if (!file) {
            return;
        }
        if (!ALLOWED_LOGO_TYPES.has(file.type) || file.size > MAX_LOGO_SIZE) {
            this.state.error = _t("Usa una imagen PNG, JPEG o WebP de hasta 4 MB.");
            input.value = "";
            return;
        }
        try {
            const dataUrl = await new Promise((resolve, reject) => {
                const reader = new FileReader();
                reader.onload = () => resolve(reader.result);
                reader.onerror = () => reject(reader.error);
                reader.readAsDataURL(file);
            });
            this.state.profile.logo_data = dataUrl.split(",")[1];
            this.state.profile.logo_preview = dataUrl;
        } catch (error) {
            console.error("Could not read the selected business logo.", error);
            this.state.error = _t("No pudimos leer esa imagen. Inténtalo con otro archivo.");
            input.value = "";
        }
    }

    nextStep() {
        if (this.canContinue && this.state.step < 4) {
            this.state.step += 1;
            this.state.error = "";
        }
    }

    previousStep() {
        if (this.state.step > 0) {
            this.state.step -= 1;
            this.state.error = "";
        }
    }

    async finishOnboarding() {
        this.state.saving = true;
        this.state.error = "";
        const profile = this.state.profile;
        const values = {
            trade_name: profile.trade_name,
            description: profile.description,
            tagline: profile.tagline,
            whatsapp: profile.whatsapp,
            business_type: profile.business_type,
            capabilities: profile.capabilities,
            primary_color: profile.primary_color,
            secondary_color: profile.secondary_color,
        };
        if (profile.logo_data) {
            values.logo_data = profile.logo_data;
        }
        try {
            const data = await this.orm.call("res.company", "ejrf_save_onboarding", [values]);
            this.applyProfileState(data);
            this.notification.add(_t("Tu negocio quedó configurado."), { type: "success" });
        } catch (error) {
            console.error("Could not save the e-JRfacture business profile.", error);
            this.state.error = _t("No pudimos guardar los cambios. Revisa la información e inténtalo nuevamente.");
            this.notification.add(this.state.error, { type: "danger" });
            return;
        } finally {
            this.state.saving = false;
        }
        try {
            const dashboard = await this.orm.call(
                "res.company",
                "ejrf_get_dashboard_data",
                []
            );
            this.state.metrics = dashboard.metrics;
            this.state.recentActivity = dashboard.recent_activity;
        } catch (error) {
            console.error("The profile was saved but the dashboard could not be loaded.", error);
            this.state.error = _t(
                "Guardamos tu configuración, pero no pudimos cargar el panel. Actualiza la página para continuar."
            );
        }
    }

    async openClients() {
        try {
            await this.action.doAction("ejrf_ui.action_ejrf_contacts");
        } catch (error) {
            console.error("Could not open the customer list.", error);
            this.notification.add(_t("No pudimos abrir tus clientes. Inténtalo nuevamente."), {
                type: "danger",
            });
        }
    }
}

registry.category("actions").add("ejrf_ui.main", EjrfMain);
