/**
 * Error Console UI for VisualStruct
 * Displays and manages errors in a floating console
 */

class ErrorConsole {
    constructor(options = {}) {
        this.options = {
            maxErrors: options.maxErrors || 100,
            autoShow: options.autoShow !== false,
            position: options.position || 'bottom-right',
            ...options
        };
        
        this.errorCount = 0;
        this.isExpanded = false;
        this.isVisible = false;
        
        this.init();
    }
    
    init() {
        // Create the error console elements
        this.createConsoleElement();
        this.createErrorBadge();
        
        // Add event listeners
        this.addEventListeners();
        
        console.info('Error Console initialized with options:', this.options);
    }
    
    createConsoleElement() {
        // Create the main console element
        const consoleEl = document.createElement('div');
        consoleEl.id = 'vs-error-console';
        consoleEl.className = 'minimized';
        
        // Create header
        const header = document.createElement('div');
        header.id = 'vs-error-console-header';
        
        const title = document.createElement('div');
        title.id = 'vs-error-console-title';
        title.innerHTML = `
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-bug-fill" viewBox="0 0 16 16">
                <path d="M4.978.855a.5.5 0 1 0-.956.29l.41 1.352A4.985 4.985 0 0 0 3 6h10a4.985 4.985 0 0 0-1.432-3.503l.41-1.352a.5.5 0 1 0-.956-.29l-.291.956A4.978 4.978 0 0 0 8 1a4.979 4.979 0 0 0-2.731.811l-.29-.956z"/>
                <path d="M13 6v1H8.5v8.975A5 5 0 0 0 13 11h.5a.5.5 0 0 1 .5.5v.5a.5.5 0 1 0 1 0v-.5a1.5 1.5 0 0 0-1.5-1.5H13V9h1.5a.5.5 0 0 0 0-1H13V7h.5A1.5 1.5 0 0 0 15 5.5V5a.5.5 0 0 0-1 0v.5a.5.5 0 0 1-.5.5H13zm-5.5 9.975V7H3V6h-.5a.5.5 0 0 1-.5-.5V5a.5.5 0 0 0-1 0v.5A1.5 1.5 0 0 0 2.5 7H3v1H1.5a.5.5 0 0 0 0 1H3v1h-.5A1.5 1.5 0 0 0 1 11.5v.5a.5.5 0 1 0 1 0v-.5a.5.5 0 0 1 .5-.5H3a5 5 0 0 0 4.5 4.975z"/>
            </svg>
            Error Console <span id="vs-error-count" class="ms-1">(0)</span>
        `;
        
        const controls = document.createElement('div');
        controls.id = 'vs-error-console-controls';
        
        // Expand/minimize button
        const expandBtn = document.createElement('button');
        expandBtn.id = 'vs-error-console-expand';
        expandBtn.innerHTML = `
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-arrows-angle-expand" viewBox="0 0 16 16">
                <path fill-rule="evenodd" d="M5.828 10.172a.5.5 0 0 0-.707 0l-4.096 4.096V11.5a.5.5 0 0 0-1 0v3.975a.5.5 0 0 0 .5.5H4.5a.5.5 0 0 0 0-1H1.732l4.096-4.096a.5.5 0 0 0 0-.707zm4.344-4.344a.5.5 0 0 0 .707 0l4.096-4.096V4.5a.5.5 0 1 0 1 0V.525a.5.5 0 0 0-.5-.5H11.5a.5.5 0 0 0 0 1h2.768l-4.096 4.096a.5.5 0 0 0 0 .707z"/>
            </svg>
        `;
        
        // Clear button
        const clearBtn = document.createElement('button');
        clearBtn.id = 'vs-error-console-clear';
        clearBtn.innerHTML = `
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-trash" viewBox="0 0 16 16">
                <path d="M5.5 5.5A.5.5 0 0 1 6 6v6a.5.5 0 0 1-1 0V6a.5.5 0 0 1 .5-.5zm2.5 0a.5.5 0 0 1 .5.5v6a.5.5 0 0 1-1 0V6a.5.5 0 0 1 .5-.5zm3 .5a.5.5 0 0 0-1 0v6a.5.5 0 0 0 1 0V6z"/>
                <path fill-rule="evenodd" d="M14.5 3a1 1 0 0 1-1 1H13v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V4h-.5a1 1 0 0 1-1-1V2a1 1 0 0 1 1-1H6a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1h3.5a1 1 0 0 1 1 1v1zM4.118 4 4 4.059V13a1 1 0 0 0 1 1h6a1 1 0 0 0 1-1V4.059L11.882 4H4.118zM2.5 3V2h11v1h-11z"/>
            </svg>
        `;
        
        // Close button
        const closeBtn = document.createElement('button');
        closeBtn.id = 'vs-error-console-close';
        closeBtn.innerHTML = `
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-x" viewBox="0 0 16 16">
                <path d="M4.646 4.646a.5.5 0 0 1 .708 0L8 7.293l2.646-2.647a.5.5 0 0 1 .708.708L8.707 8l2.647 2.646a.5.5 0 0 1-.708.708L8 8.707l-2.646 2.647a.5.5 0 0 1-.708-.708L7.293 8 4.646 5.354a.5.5 0 0 1 0-.708z"/>
            </svg>
        `;
        
        controls.appendChild(expandBtn);
        controls.appendChild(clearBtn);
        controls.appendChild(closeBtn);
        
        header.appendChild(title);
        header.appendChild(controls);
        
        // Create content area
        const content = document.createElement('div');
        content.id = 'vs-error-console-content';
        
        // Assemble the console
        consoleEl.appendChild(header);
        consoleEl.appendChild(content);
        
        // Add to the DOM
        document.body.appendChild(consoleEl);
    }
    
    createErrorBadge() {
        const badge = document.createElement('div');
        badge.id = 'vs-error-badge';
        badge.innerHTML = `
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" fill="currentColor" class="bi bi-bug-fill" viewBox="0 0 16 16">
                <path d="M4.978.855a.5.5 0 1 0-.956.29l.41 1.352A4.985 4.985 0 0 0 3 6h10a4.985 4.985 0 0 0-1.432-3.503l.41-1.352a.5.5 0 1 0-.956-.29l-.291.956A4.978 4.978 0 0 0 8 1a4.979 4.979 0 0 0-2.731.811l-.29-.956z"/>
                <path d="M13 6v1H8.5v8.975A5 5 0 0 0 13 11h.5a.5.5 0 0 1 .5.5v.5a.5.5 0 1 0 1 0v-.5a1.5 1.5 0 0 0-1.5-1.5H13V9h1.5a.5.5 0 0 0 0-1H13V7h.5A1.5 1.5 0 0 0 15 5.5V5a.5.5 0 0 0-1 0v.5a.5.5 0 0 1-.5.5H13zm-5.5 9.975V7H3V6h-.5a.5.5 0 0 1-.5-.5V5a.5.5 0 0 0-1 0v.5A1.5 1.5 0 0 0 2.5 7H3v1H1.5a.5.5 0 0 0 0 1H3v1h-.5A1.5 1.5 0 0 0 1 11.5v.5a.5.5 0 1 0 1 0v-.5a.5.5 0 0 1 .5-.5H3a5 5 0 0 0 4.5 4.975z"/>
            </svg>
            <span>0</span>
        `;
        
        // Initially hidden until first error
        badge.style.display = 'none';
        
        // Add to the DOM
        document.body.appendChild(badge);
    }
    
    addEventListeners() {
        // Toggle console expansion on header click
        const header = document.getElementById('vs-error-console-header');
        header.addEventListener('click', (e) => {
            // Don't toggle if clicking control buttons
            if (e.target.closest('#vs-error-console-controls')) return;
            this.toggleExpand();
        });
        
        // Expand/minimize button
        const expandBtn = document.getElementById('vs-error-console-expand');
        expandBtn.addEventListener('click', () => this.toggleExpand());
        
        // Clear button
        const clearBtn = document.getElementById('vs-error-console-clear');
        clearBtn.addEventListener('click', () => this.clearErrors());
        
        // Close button
        const closeBtn = document.getElementById('vs-error-console-close');
        closeBtn.addEventListener('click', () => this.hide());
        
        // Error badge (show console when clicked)
        const badge = document.getElementById('vs-error-badge');
        badge.addEventListener('click', () => this.show());
    }
    
    show() {
        const consoleEl = document.getElementById('vs-error-console');
        consoleEl.style.display = 'block';
        
        // Hide the badge when console is shown
        const badge = document.getElementById('vs-error-badge');
        badge.style.display = 'none';
        
        this.isVisible = true;
    }
    
    hide() {
        const consoleEl = document.getElementById('vs-error-console');
        consoleEl.style.display = 'none';
        
        // Show the badge when console is hidden (if there are errors)
        if (this.errorCount > 0) {
            const badge = document.getElementById('vs-error-badge');
            badge.style.display = 'flex';
        }
        
        this.isVisible = false;
    }
    
    toggleExpand() {
        const consoleEl = document.getElementById('vs-error-console');
        this.isExpanded = !this.isExpanded;
        
        if (this.isExpanded) {
            consoleEl.classList.remove('minimized');
            consoleEl.classList.add('expanded');
            
            // Update expand button icon
            const expandBtn = document.getElementById('vs-error-console-expand');
            expandBtn.innerHTML = `
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-arrows-angle-contract" viewBox="0 0 16 16">
                    <path fill-rule="evenodd" d="M.172 15.828a.5.5 0 0 0 .707 0l4.096-4.096V14.5a.5.5 0 1 0 1 0v-3.975a.5.5 0 0 0-.5-.5H1.5a.5.5 0 0 0 0 1h2.768L.172 15.121a.5.5 0 0 0 0 .707zM15.828.172a.5.5 0 0 0-.707 0l-4.096 4.096V1.5a.5.5 0 1 0-1 0v3.975a.5.5 0 0 0 .5.5H14.5a.5.5 0 0 0 0-1h-2.768L15.828.879a.5.5 0 0 0 0-.707z"/>
                </svg>
            `;
        } else {
            consoleEl.classList.remove('expanded');
            consoleEl.classList.add('minimized');
            
            // Update expand button icon
            const expandBtn = document.getElementById('vs-error-console-expand');
            expandBtn.innerHTML = `
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-arrows-angle-expand" viewBox="0 0 16 16">
                    <path fill-rule="evenodd" d="M5.828 10.172a.5.5 0 0 0-.707 0l-4.096 4.096V11.5a.5.5 0 0 0-1 0v3.975a.5.5 0 0 0 .5.5H4.5a.5.5 0 0 0 0-1H1.732l4.096-4.096a.5.5 0 0 0 0-.707zm4.344-4.344a.5.5 0 0 0 .707 0l4.096-4.096V4.5a.5.5 0 1 0 1 0V.525a.5.5 0 0 0-.5-.5H11.5a.5.5 0 0 0 0 1h2.768l-4.096 4.096a.5.5 0 0 0 0 .707z"/>
                </svg>
            `;
        }
    }
    
    addError(errorData) {
        const content = document.getElementById('vs-error-console-content');
        
        // Create error item element
        const errorItem = document.createElement('div');
        errorItem.className = 'error-item';
        
        // Format the timestamp
        const timestamp = errorData.timestamp 
            ? new Date(errorData.timestamp).toLocaleTimeString()
            : new Date().toLocaleTimeString();
        
        // Format the error type
        const errorType = errorData.type || 'unknown';
        
        // Format the error message
        const errorMessage = errorData.message || 'Unknown error';
        
        // Format the error details (stack trace or full error object)
        let errorDetails = '';
        if (errorData.stack) {
            errorDetails = errorData.stack;
        } else {
            try {
                errorDetails = JSON.stringify(errorData, null, 2);
            } catch (e) {
                errorDetails = 'Error details unavailable';
            }
        }
        
        // Build the error item HTML
        errorItem.innerHTML = `
            <div class="error-timestamp">${timestamp}</div>
            <div class="error-type">${errorType}</div>
            <div class="error-message">${errorMessage}</div>
            <div class="error-details">
                <pre>${errorDetails}</pre>
            </div>
        `;
        
        // Add to console
        content.appendChild(errorItem);
        content.scrollTop = content.scrollHeight;
        
        // Update error count
        this.errorCount++;
        document.getElementById('vs-error-count').textContent = `(${this.errorCount})`;
        
        // Update error badge
        const badge = document.getElementById('vs-error-badge');
        badge.querySelector('span').textContent = this.errorCount;
        
        // Show badge if console is hidden
        if (!this.isVisible) {
            badge.style.display = 'flex';
        }
        
        // Show console if auto-show is enabled
        if (this.options.autoShow && !this.isVisible) {
            this.show();
        }
        
        // Limit the number of errors displayed
        while (content.children.length > this.options.maxErrors) {
            content.removeChild(content.firstChild);
        }
    }
    
    clearErrors() {
        const content = document.getElementById('vs-error-console-content');
        content.innerHTML = '';
        
        // Reset error count
        this.errorCount = 0;
        document.getElementById('vs-error-count').textContent = '(0)';
        
        // Update error badge
        const badge = document.getElementById('vs-error-badge');
        badge.querySelector('span').textContent = '0';
        
        // Hide badge if no errors
        if (!this.isVisible) {
            badge.style.display = 'none';
        }
    }
}

// Initialize the error console
document.addEventListener('DOMContentLoaded', function() {
    window.errorConsole = new ErrorConsole();

    // Connect error console to error logger
    if (window.errorLogger) {
        const originalLogError = window.errorLogger.logError;
        window.errorLogger.logError = function(errorData) {
            // Call original method
            originalLogError.call(window.errorLogger, errorData);
            
            // Add to console UI
            if (window.errorConsole) {
                window.errorConsole.addError(errorData);
            }
        };
    }
});