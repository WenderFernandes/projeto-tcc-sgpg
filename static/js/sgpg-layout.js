/* Controle responsivo da sidebar.
 * > 1200px: fixa (260px) | 993-1200px: recolhível (260px/70px) | até 992px: offcanvas
 *
 * API em window.SGPG.Layout: toggleSidebar, collapseSidebar, expandSidebar,
 * closeMobileSidebar e restoreState.
 */

window.SGPG = window.SGPG || {};

window.SGPG.Layout = (function () {
    var STORAGE_KEY = 'sgpg_sidebar_state';
    var sidebar, overlay, menuToggle, resizeTimer;

    
    /* Inicialização                                                        */
    
    function init() {
        sidebar     = document.getElementById('sidebar');
        overlay     = document.getElementById('sidebarOverlay');
        menuToggle  = document.getElementById('menuToggle');

        if (!sidebar) return;

        restoreState();
        _bindEvents();
    }

    
    /* Detecção de modo                                                     */
    
    function _mode() {
        var w = window.innerWidth;
        if (w > 992) return 'desktop'; // desktop e notebook: colapso
        return 'mobile';               // tablet e celular: offcanvas
    }

    
    /* API pública                                                          */
    
    function toggleSidebar() {
        var m = _mode();
        if (m === 'desktop') _toggleCollapse();
        else                 _toggleMobile();
    }

    function collapseSidebar() {
        sidebar.classList.add('sidebar-collapsed');
        document.body.classList.add('sidebar-collapsed');
        try { localStorage.setItem(STORAGE_KEY, 'collapsed'); } catch (e) {}
    }

    function expandSidebar() {
        sidebar.classList.remove('sidebar-collapsed');
        document.body.classList.remove('sidebar-collapsed');
        try { localStorage.setItem(STORAGE_KEY, 'expanded'); } catch (e) {}
    }

    function closeMobileSidebar() {
        sidebar.classList.remove('active');
        if (overlay) overlay.classList.remove('active');
        document.body.style.overflow = '';
    }

    function restoreState() {
        var m = _mode();

        if (m === 'desktop') {
            /* Desktop e Notebook: restaura estado salvo */
            var saved;
            try { saved = localStorage.getItem(STORAGE_KEY); } catch (e) {}
            if (saved === 'collapsed') {
                sidebar.classList.add('sidebar-collapsed');
                document.body.classList.add('sidebar-collapsed');
            } else {
                sidebar.classList.remove('sidebar-collapsed');
                document.body.classList.remove('sidebar-collapsed');
            }
            closeMobileSidebar();

        } else {
            /* Tablet / Mobile: sempre começa fechada */
            closeMobileSidebar();
            sidebar.classList.remove('sidebar-collapsed');
            document.body.classList.remove('sidebar-collapsed');
        }
    }

    
    /* Internos                                                             */
    
    function _toggleCollapse() {
        if (sidebar.classList.contains('sidebar-collapsed')) expandSidebar();
        else collapseSidebar();
    }

    function _toggleMobile() {
        if (sidebar.classList.contains('active')) closeMobileSidebar();
        else _openMobileSidebar();
    }

    function _openMobileSidebar() {
        sidebar.classList.remove('sidebar-collapsed');
        document.body.classList.remove('sidebar-collapsed');
        sidebar.classList.add('active');
        if (overlay) overlay.classList.add('active');
        document.body.style.overflow = 'hidden';
    }

    function _bindEvents() {
        /* Botão hamburger */
        if (menuToggle) {
            menuToggle.addEventListener('click', toggleSidebar);
        }

        /* Fechar ao clicar no overlay */
        if (overlay) {
            overlay.addEventListener('click', closeMobileSidebar);
        }

        /* Fechar sidebar ao navegar (tablet/mobile) */
        var navLinks = sidebar.querySelectorAll('.nav-link');
        Array.prototype.forEach.call(navLinks, function (link) {
            link.addEventListener('click', function () {
                if (_mode() === 'mobile') closeMobileSidebar();
            });
        });

        /* Reajustar ao redimensionar */
        window.addEventListener('resize', function () {
            clearTimeout(resizeTimer);
            resizeTimer = setTimeout(restoreState, 150);
        });
    }

    
    /* Exportação                                                           */
    
    return {
        init:               init,
        toggleSidebar:      toggleSidebar,
        collapseSidebar:    collapseSidebar,
        expandSidebar:      expandSidebar,
        closeMobileSidebar: closeMobileSidebar,
        restoreState:       restoreState
    };
}());

/* SGPG.Modal: controle genérico de modais (.sgpg-modal-overlay).
 * Uso: SGPG.Modal.open(id) / SGPG.Modal.close(id). Fecha com ESC ou clique fora.
 */
window.SGPG.Modal = (function () {

    function open(id) {
        var modal = document.getElementById(id);
        if (!modal) return;
        modal.style.display = 'flex';
        modal.setAttribute('aria-hidden', 'false');
        document.body.style.overflow = 'hidden';
    }

    function close(target) {
        var modal = typeof target === 'string' ? document.getElementById(target) : target;
        if (!modal) return;
        modal.style.display = 'none';
        modal.setAttribute('aria-hidden', 'true');
        document.body.style.overflow = '';
    }

    /* Clique fora do conteúdo fecha a modal */
    document.addEventListener('click', function (event) {
        if (event.target.classList && event.target.classList.contains('sgpg-modal-overlay')) {
            close(event.target);
        }
    });

    /* ESC fecha qualquer modal aberta */
    document.addEventListener('keydown', function (event) {
        if (event.key !== 'Escape') return;
        var overlays = document.querySelectorAll('.sgpg-modal-overlay');
        Array.prototype.forEach.call(overlays, function (overlay) {
            if (overlay.style.display === 'flex') {
                close(overlay);
            }
        });
    });

    return { open: open, close: close };
}());

document.addEventListener('DOMContentLoaded', function () {
    window.SGPG.Layout.init();
});
