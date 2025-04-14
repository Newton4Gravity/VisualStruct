/**
 * VisualStruct Error Logger
 * Captures client-side errors and reports them to the server
 */

class ErrorLogger {
    constructor(options = {}) {
        this.options = {
            endpoint: options.endpoint || '/log-error',
            captureGlobalErrors: options.captureGlobalErrors !== false,
            capturePromiseRejections: options.capturePromiseRejections !== false,
            captureConsoleErrors: options.captureConsoleErrors !== false,
            captureNetworkErrors: options.captureNetworkErrors !== false,
            applicationVersion: options.applicationVersion || '1.0',
            maxErrorsPerSession: options.maxErrorsPerSession || 10,
            ...options
        };

        this.errorsLogged = 0;
        this.init();
    }

    init() {
        if (this.options.captureGlobalErrors) {
            this.setupGlobalErrorHandler();
        }

        if (this.options.capturePromiseRejections) {
            this.setupPromiseRejectionHandler();
        }

        if (this.options.captureConsoleErrors) {
            this.setupConsoleErrorHandler();
        }

        if (this.options.captureNetworkErrors) {
            this.setupFetchErrorHandler();
        }

        console.info('ErrorLogger initialized with options:', this.options);
    }

    setupGlobalErrorHandler() {
        window.addEventListener('error', (event) => {
            this.logError({
                type: 'runtime',
                message: event.message,
                source: event.filename,
                lineno: event.lineno,
                colno: event.colno,
                stack: event.error ? event.error.stack : undefined
            });
        });
    }

    setupPromiseRejectionHandler() {
        window.addEventListener('unhandledrejection', (event) => {
            let message = 'Unknown Promise Rejection';
            let stack = '';
            
            if (typeof event.reason === 'string') {
                message = event.reason;
            } else if (event.reason instanceof Error) {
                message = event.reason.message;
                stack = event.reason.stack;
            } else if (event.reason) {
                message = String(event.reason);
            }
            
            this.logError({
                type: 'promise_rejection',
                message: message,
                stack: stack
            });
        });
    }

    setupConsoleErrorHandler() {
        const originalConsoleError = console.error;
        console.error = (...args) => {
            this.logError({
                type: 'console_error',
                message: args.map(arg => {
                    if (arg instanceof Error) {
                        return arg.message;
                    }
                    return String(arg);
                }).join(' '),
                details: args.map(arg => {
                    if (arg instanceof Error) {
                        return {
                            message: arg.message,
                            stack: arg.stack
                        };
                    }
                    return arg;
                })
            });
            originalConsoleError.apply(console, args);
        };
    }

    setupFetchErrorHandler() {
        const originalFetch = window.fetch;
        window.fetch = async (...args) => {
            try {
                const response = await originalFetch(...args);
                if (!response.ok) {
                    this.logError({
                        type: 'network_error',
                        status: response.status,
                        statusText: response.statusText,
                        url: typeof args[0] === 'string' ? args[0] : args[0].url
                    });
                }
                return response;
            } catch (error) {
                this.logError({
                    type: 'fetch_error',
                    message: error.message,
                    stack: error.stack,
                    url: typeof args[0] === 'string' ? args[0] : (args[0] ? args[0].url : 'unknown')
                });
                throw error;
            }
        };
    }

    logError(errorData) {
        // Check if we've reached the maximum number of errors to log
        if (this.errorsLogged >= this.options.maxErrorsPerSession) {
            return;
        }
        
        this.errorsLogged++;
        
        // Add metadata
        const payload = {
            ...errorData,
            timestamp: new Date().toISOString(),
            userAgent: navigator.userAgent,
            url: window.location.href,
            applicationVersion: this.options.applicationVersion,
            sessionId: this.getSessionId()
        };
        
        // Add last user interaction if available
        if (window.lastUserInteraction) {
            payload.lastUserInteraction = window.lastUserInteraction;
        }

        // Log to console for debugging
        console.warn('Error captured by ErrorLogger:', payload);
        
        // Send to server
        this.sendToServer(payload);
        
        // Display in error console if it exists
        this.displayInConsole(payload);
    }

    sendToServer(payload) {
        fetch(this.options.endpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(payload),
            // Use keepalive to ensure the request is sent even if the page is unloading
            keepalive: true
        }).catch(err => {
            console.warn('Failed to send error to server:', err);
            // Store in local storage as fallback
            this.storeErrorLocally(payload);
        });
    }

    storeErrorLocally(payload) {
        try {
            const errors = JSON.parse(localStorage.getItem('vs_unsent_errors') || '[]');
            errors.push(payload);
            // Limit the number of stored errors
            while (errors.length > 50) {
                errors.shift();
            }
            localStorage.setItem('vs_unsent_errors', JSON.stringify(errors));
        } catch (e) {
            console.warn('Failed to store error locally:', e);
        }
    }

    displayInConsole(payload) {
        const errorConsole = document.getElementById('vs-error-console-content');
        if (errorConsole) {
            const errorItem = document.createElement('div');
            errorItem.className = 'error-item';
            errorItem.innerHTML = `
                <div class="error-timestamp">${new Date(payload.timestamp).toLocaleTimeString()}</div>
                <div class="error-type">${payload.type}</div>
                <div class="error-message">${payload.message || 'Unknown error'}</div>
                <div class="error-details">
                    <pre>${payload.stack || JSON.stringify(payload, null, 2)}</pre>
                </div>
            `;
            errorConsole.appendChild(errorItem);
            
            // Scroll to bottom
            errorConsole.scrollTop = errorConsole.scrollHeight;
            
            // Show the console if it's hidden
            const console = document.getElementById('vs-error-console');
            if (console && console.style.display === 'none') {
                console.style.display = 'block';
            }
        }
    }

    getSessionId() {
        let sessionId = sessionStorage.getItem('vs_session_id');
        if (!sessionId) {
            sessionId = 'session_' + Math.random().toString(36).substring(2, 15);
            sessionStorage.setItem('vs_session_id', sessionId);
        }
        return sessionId;
    }

    // Track user interactions to help with error context
    trackUserInteractions() {
        const interactionEvents = ['click', 'input', 'change', 'submit'];
        
        interactionEvents.forEach(eventType => {
            document.addEventListener(eventType, (event) => {
                let target = event.target;
                let elementDescription = this.describeElement(target);
                
                window.lastUserInteraction = {
                    type: eventType,
                    element: elementDescription,
                    timestamp: new Date().toISOString()
                };
            }, true);
        });
    }

    describeElement(element) {
        if (!element || !element.tagName) return 'unknown';
        
        let description = element.tagName.toLowerCase();
        
        if (element.id) {
            description += `#${element.id}`;
        } else if (element.className && typeof element.className === 'string') {
            description += `.${element.className.split(' ')[0]}`;
        }
        
        // Add data attributes
        if (element.dataset) {
            const dataKeys = Object.keys(element.dataset);
            if (dataKeys.length > 0) {
                description += ` [data-${dataKeys[0]}="${element.dataset[dataKeys[0]]}"]`;
            }
        }
        
        // Add text content hint (truncated)
        const textContent = element.textContent || '';
        if (textContent.trim()) {
            description += ` "${textContent.trim().substring(0, 20)}${textContent.length > 20 ? '...' : ''}"`;
        }
        
        return description;
    }

    // Check and send any unsent errors from previous sessions
    sendUnsentErrors() {
        try {
            const errors = JSON.parse(localStorage.getItem('vs_unsent_errors') || '[]');
            if (errors.length === 0) return;
            
            console.info(`Attempting to send ${errors.length} unsent errors from previous sessions`);
            
            // Send in batches to avoid overloading the server
            const batchSize = 5;
            const batches = [];
            
            for (let i = 0; i < errors.length; i += batchSize) {
                batches.push(errors.slice(i, i + batchSize));
            }
            
            Promise.all(batches.map(batch => {
                return fetch(this.options.endpoint, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        type: 'batch',
                        errors: batch
                    })
                });
            }))
            .then(() => {
                localStorage.removeItem('vs_unsent_errors');
                console.info('Successfully sent all unsent errors');
            })
            .catch(err => {
                console.warn('Failed to send some unsent errors:', err);
            });
        } catch (e) {
            console.warn('Failed to process unsent errors:', e);
            localStorage.removeItem('vs_unsent_errors');
        }
    }
}

// Initialize error logger
const errorLogger = new ErrorLogger({
    applicationVersion: 'VisualStruct HD 1.0'
});

// Track user interactions for better error context
errorLogger.trackUserInteractions();

// Send any unsent errors from previous sessions
window.addEventListener('load', () => {
    setTimeout(() => errorLogger.sendUnsentErrors(), 5000);
});

// Expose globally
window.errorLogger = errorLogger;