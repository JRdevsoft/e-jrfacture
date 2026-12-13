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
            busy: false,
            editingClient: false,
            error: "",
            onboardingCompleted: false,
            editingProfile: false,
            canConfigure: false,
            companyId: false,
            companyName: "",
            businessTypes: [],
            capabilityOptions: [],
            step: 0,
            metrics: [],
            recentActivity: [],
            view: "dashboard",
            commerce: {
                salesToday: 0,
                pendingQuotes: 0,
                webOrders: 0,
                webQuotes: 0,
                pendingInvoices: 0,
                receivable: 0,
                collectionsToday: 0,
                clients: 0,
                articles: 0,
                recent: [],
                currency: "",
                symbol: "",
                canReadSales: false,
                canReadAccounting: false,
            },
            orders: [],
            selectedOrder: false,
            invoice: false,
            paymentMethods: [],
            paymentAmount: 0,
            paymentJournalId: 0,
            receivables: [],
            receivableFilter: "all",
            clientQuery: "",
            clients: [],
            clientForm: {name: "", company_type: "person", phone: "", email: "", street: "", city: "", notes: ""},
            productQuery: "",
            products: [],
            productForm: {name: "", type: "consu", code: "", price: 0, description: ""},
            partnerSearch: "",
            partnerResults: [],
            selectedPartner: false,
            documentLines: [],
            documentId: false,
            documentDirty: true,
            documentLine: {product_id: 0, quantity: 1, price: 0},
            documentTotals: {subtotal: 0, tax: 0, total: 0, currency: "", symbol: ""},
            recentDocuments: [],
            quickSale: false,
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

    activityLabel(state) {
        return {draft: _t("Cotización"), sent: _t("Cotización enviada"), sale: _t("Venta confirmada"), done: _t("Venta confirmada"), cancel: _t("Cancelada")}[state] || _t("Documento");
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
            ["inventory", _t("Inventario")],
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
                await this.loadCommerceDashboard();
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
            this.state.editingProfile = false;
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
            await this.loadCommerceDashboard();
        } catch (error) {
            console.error("The profile was saved but the dashboard could not be loaded.", error);
            this.state.error = _t(
                "Guardamos tu configuración, pero no pudimos cargar el panel. Actualiza la página para continuar."
            );
        }
    }

    async openClients() {
        this.openCommerceView("clients");
    }

    openCommerceView(view) {
        this.state.view = view;
        this.state.error = "";
        if (view === "clients") {
            this.searchClients();
        } else if (view === "products") {
            this.searchProducts();
        } else if (view === "quotation" || view === "quick_sale") {
            this.state.quickSale = view === "quick_sale";
            this.startDocument(view === "quick_sale");
        } else if (view === "documents") {
            this.loadRecentDocuments();
        } else if (view === "dashboard") {
            this.loadCommerceDashboard();
        } else if (view === "orders") {
            this.loadOrders();
        } else if (view === "receivables") {
            this.loadReceivables();
        }
    }

    async loadCommerceDashboard() {
        try {
            const data = await this.orm.call("sale.order", "ejrf_dashboard", []);
            this.state.commerce = {
                salesToday: data.sales_today,
                pendingQuotes: data.pending_quotes,
                webOrders: data.web_orders || 0,
                webQuotes: data.web_quotes || 0,
                pendingInvoices: data.pending_invoices || 0,
                receivable: data.receivable || 0,
                collectionsToday: data.collections_today || 0,
                clients: data.clients,
                articles: data.articles,
                recent: data.recent,
                currency: data.currency,
                symbol: data.symbol,
                canReadSales: data.can_read_sales,
                canReadAccounting: data.can_read_accounting,
            };
        } catch (error) {
            console.error("Could not load commerce dashboard data.", error);
        }
    }

    async searchClients() {
        try {
            this.state.clients = await this.orm.call(
                "res.partner",
                "ejrf_search_contacts",
                [this.state.clientQuery, 30]
            );
        } catch (error) {
            this.state.error = _t("No pudimos buscar los clientes.");
        }
    }

    async createClient() {
        if (this.state.busy) return;
        if (!this.state.clientForm.name.trim()) {
            this.state.error = _t("Escribe el nombre del cliente.");
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            const record = await this.orm.call(
                "res.partner",
                this.state.editingClient ? "ejrf_update_contact" : "ejrf_create_quick_contact",
                this.state.editingClient ? [this.state.editingClient, this.state.clientForm] : [this.state.clientForm]
            );
            this.state.editingClient = false;
            this.state.clientForm = {name: "", company_type: "person", phone: "", email: "", street: "", city: "", notes: ""};
            this.notification.add(_t("Cliente creado correctamente."), {type: "success"});
            await this.searchClients();
            if (this.state.partnerSearch) {
                this.state.selectedPartner = record;
            }
        } catch (error) {
            console.error("Could not create quick client.", error);
            this.state.error = _t("No pudimos crear el cliente.");
        } finally {
            this.state.busy = false;
        }
    }

    editClient(client) {
        this.state.editingClient = client.id;
        this.state.clientForm = {...this.state.clientForm, ...client};
    }

    async openDocument(orderId) {
        try {
            const order = await this.orm.call("sale.order", "ejrf_order_detail", [orderId]);
            if (order.state === "sale") {
                this.openCommerceView("orders");
                await this.openOrder(order.id);
                return;
            }
            this.startDocument(false);
            this.state.view = "quotation";
            this.state.documentId = order.id;
            this.state.documentDirty = false;
            this.state.selectedPartner = {id: order.partner_id, name: order.partner_name};
            this.state.documentLines = order.lines;
            this.state.documentTotals = order;
        } catch (error) {
            this.state.error = this.humanizeCommerceError(error);
        }
    }

    async searchPartners() {
        try {
            this.state.partnerResults = await this.orm.call(
                "res.partner",
                "ejrf_search_contacts",
                [this.state.partnerSearch, 10]
            );
        } catch (error) {
            this.state.error = _t("No pudimos buscar clientes.");
        }
    }

    selectPartner(partner) {
        this.state.selectedPartner = partner;
        this.state.partnerResults = [];
    }

    async searchProducts() {
        try {
            this.state.products = await this.orm.call(
                "product.template",
                "ejrf_search_articles",
                [this.state.productQuery, 30]
            );
        } catch (error) {
            this.state.error = _t("No pudimos buscar productos o servicios.");
        }
    }

    async createProduct() {
        if (this.state.busy) return;
        if (!this.state.productForm.name.trim()) {
            this.state.error = _t("Escribe el nombre del artículo.");
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            await this.orm.call(
                "product.template",
                "ejrf_create_article",
                [this.state.productForm]
            );
            this.state.productForm = {name: "", type: "consu", code: "", price: 0, description: ""};
            this.notification.add(_t("Artículo creado correctamente."), {type: "success"});
            await this.searchProducts();
        } catch (error) {
            console.error("Could not create product or service.", error);
            this.state.error = _t("No pudimos crear el artículo.");
        } finally {
            this.state.busy = false;
        }
    }

    async publishProduct(product) {
        if (this.state.busy) return;
        this.state.busy = true;
        try {
            await this.orm.call("product.template", "ejrf_set_article_publication", [product.id, !product.is_published, product.web_mode]);
            await this.searchProducts();
            this.notification.add(_t("Publicación actualizada."), {type: "success"});
        } catch (error) {
            this.state.error = this.humanizeCommerceError(error);
        } finally {
            this.state.busy = false;
        }
    }

    startDocument(quick) {
        this.state.quickSale = quick;
        this.state.selectedPartner = false;
        this.state.partnerSearch = "";
        this.state.partnerResults = [];
        this.state.documentLines = [];
        this.state.documentId = false;
        this.state.documentLine = {product_id: 0, quantity: 1, price: 0};
        this.state.productQuery = "";
        this.state.products = [];
        this.state.documentTotals = {subtotal: 0, tax: 0, total: 0, currency: "", symbol: ""};
    }

    async searchDocumentProducts() {
        await this.searchProducts();
    }

    selectDocumentProduct(product) {
        this.state.documentLine = {
            product_id: product.product_id,
            quantity: 1,
            price: product.price,
        };
    }

    addDocumentLine() {
        if (!this.state.documentLine.product_id) {
            this.state.error = _t("Selecciona un producto o servicio.");
            return;
        }
        if (Number(this.state.documentLine.quantity) <= 0) {
            this.state.error = _t("La cantidad debe ser mayor que cero.");
            return;
        }
        const product = this.state.products.find((item) => item.product_id === this.state.documentLine.product_id);
        const existing = this.state.documentLines.find(line => line.product_id === this.state.documentLine.product_id);
        if (existing) {
            existing.quantity += Number(this.state.documentLine.quantity);
            existing.price = Number(this.state.documentLine.price);
        } else this.state.documentLines.push({
            product_id: this.state.documentLine.product_id,
            name: product ? product.name : _t("Artículo"),
            quantity: Number(this.state.documentLine.quantity),
            price: Number(this.state.documentLine.price),
        });
        this.state.documentLine = {product_id: 0, quantity: 1, price: 0};
        this.state.error = "";
        this.refreshDocumentTotals();
    }

    removeDocumentLine(index) {
        this.state.documentLines.splice(index, 1);
        this.refreshDocumentTotals();
    }

    removeDocumentLineByProduct(productId) {
        const index = this.state.documentLines.findIndex((line) => line.product_id === productId);
        if (index >= 0) {
            this.removeDocumentLine(index);
        }
    }

    refreshDocumentTotals() {
        this.state.documentDirty = true;
        const subtotal = this.state.documentLines.reduce(
            (sum, line) => sum + line.quantity * line.price,
            0
        );
        this.state.documentTotals.subtotal = subtotal;
        this.state.documentTotals.tax = 0;
        this.state.documentTotals.total = subtotal;
        this.state.documentTotals.symbol = this.state.commerce.symbol;
        this.state.documentTotals.currency = this.state.commerce.currency;
    }

    async saveDocument(confirm) {
        if (this.state.busy) return;
        if (!this.state.quickSale && !this.state.selectedPartner) {
            this.state.error = _t("Selecciona un cliente para continuar.");
            return;
        }
        if (!this.state.documentLines.length) {
            this.state.error = _t("Agrega al menos un producto o servicio.");
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            let order;
            let confirmed = false;
            {
                order = await this.orm.call("sale.order", "ejrf_create_document", [{
                    partner_id: this.state.selectedPartner ? this.state.selectedPartner.id : 0,
                    quick_sale: this.state.quickSale,
                    lines: this.state.documentLines,
                    order_id: this.state.documentId || 0,
                }]);
                this.state.documentId = order.id;
                this.state.documentDirty = false;
                this.state.documentLines = order.lines;
                if (confirm) {
                    order = await this.orm.call("sale.order", "ejrf_confirm", [order.id]);
                    confirmed = true;
                }
            }
            if (confirmed) {
                this.state.documentTotals = {
                    subtotal: order.subtotal,
                    tax: order.tax,
                    total: order.total,
                    currency: order.currency,
                    symbol: order.symbol,
                };
                this.notification.add(_t("Venta confirmada correctamente."), {type: "success"});
            } else {
                this.state.documentTotals = {
                    subtotal: order.subtotal,
                    tax: order.tax,
                    total: order.total,
                    currency: order.currency,
                    symbol: order.symbol,
                };
                this.notification.add(_t("Cotización guardada correctamente."), {type: "success"});
            }
            await this.loadCommerceDashboard();
            if (confirmed) {
                this.openCommerceView("orders");
                await this.openOrder(order.id);
            }
        } catch (error) {
            console.error("Could not save or confirm the document.", error);
            this.state.error = this.humanizeCommerceError(error);
        } finally {
            this.state.busy = false;
        }
    }

    humanizeCommerceError(error) {
        const message = error && (error.data ? error.data.message : error.message);
        if (message && /AccessError|permission|permiso/i.test(message)) {
            return _t("No tienes permiso para realizar esta operación.");
        }
        return _t("No pudimos guardar la operación. Revisa los datos e inténtalo nuevamente.");
    }

    async loadRecentDocuments() {
        try {
            this.state.recentDocuments = await this.orm.call(
                "sale.order",
                "ejrf_recent_documents",
                [20]
            );
        } catch (error) {
            this.state.error = _t("No pudimos consultar las cotizaciones y ventas.");
        }
    }

    async loadOrders() {
        try {
            this.state.orders = await this.orm.call("sale.order", "ejrf_confirmed_orders", [50]);
        } catch (error) {
            this.state.error = this.humanizeCommerceError(error);
        }
    }

    async openOrder(orderId) {
        try {
            this.state.selectedOrder = await this.orm.call("sale.order", "ejrf_order_detail", [orderId]);
            this.state.invoice = this.state.selectedOrder.invoices && this.state.selectedOrder.invoices[0]
                ? this.state.selectedOrder.invoices[0]
                : false;
            if (this.state.invoice) {
                await this.loadPaymentMethods();
                this.state.paymentAmount = this.state.invoice.pending;
            }
        } catch (error) {
            this.state.error = this.humanizeCommerceError(error);
        }
    }

    async invoiceSelectedOrder() {
        if (this.state.busy) return;
        if (!this.state.selectedOrder) {
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            this.state.invoice = await this.orm.call(
                "sale.order",
                "ejrf_invoice_sale",
                [this.state.selectedOrder.id]
            );
            this.state.paymentAmount = this.state.invoice.pending;
            await this.loadPaymentMethods();
            await this.loadOrders();
            this.notification.add(_t("Factura emitida correctamente."), {type: "success"});
        } catch (error) {
            this.state.error = this.humanizeCommerceError(error);
        } finally {
            this.state.busy = false;
        }
    }

    async loadPaymentMethods() {
        try {
            this.state.paymentMethods = await this.orm.call("account.move", "ejrf_payment_methods", []);
            if (this.state.paymentMethods.length && !this.state.paymentJournalId) {
                this.state.paymentJournalId = this.state.paymentMethods[0].id;
            }
        } catch (error) {
            this.state.error = this.humanizeCommerceError(error);
        }
    }

    async registerPayment() {
        if (this.state.busy) return;
        if (!this.state.invoice) {
            this.state.error = _t("Primero emite la factura.");
            return;
        }
        if (!this.state.paymentJournalId) {
            this.state.error = _t("Configura al menos un método de cobro para continuar.");
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            this.state.invoice = await this.orm.call("account.move", "ejrf_register_payment", [
                this.state.invoice.id,
                Number(this.state.paymentAmount),
                Number(this.state.paymentJournalId),
            ]);
            this.state.paymentAmount = this.state.invoice.pending;
            await this.loadCommerceDashboard();
            this.notification.add(_t("Pago registrado correctamente."), {type: "success"});
        } catch (error) {
            this.state.error = this.humanizeCommerceError(error);
        } finally {
            this.state.busy = false;
        }
    }

    async loadReceivables() {
        try {
            this.state.receivables = await this.orm.call(
                "account.move",
                "ejrf_receivables",
                [this.state.receivableFilter, 100]
            );
        } catch (error) {
            this.state.error = this.humanizeCommerceError(error);
        }
    }
}

registry.category("actions").add("ejrf_ui.main", EjrfMain);
