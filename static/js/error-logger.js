/**
 * VisualStruct Error Logger
 * Captures client-side errors and reports them to the server
 */

class ErrorLogger {
    constructor(options = {}) {
        this.options = {
            endpoint: options.endpoint || '/log-client-error',
            captureConsoleErrors: options.captureConsoleErrors !== false,
            capturePromiseRejections: options.capturePromiseRejections !== false,
            captureNetworkErrors: options.captureNetworkErrors !== false,
            captureUserInteractions: options.captureUserInteractions !== false,
            includeUserInfo: options.includeUserInfo !== false,
            storageKey: options.storageKey || 'vs_unsent_errors',
            maxStoredErrors: options.maxStoredErrors || 50,
            ...options
        };
        
        this.sessionId = this.getSessionId();
        this.unsentErrors = [];
        
        // Load any unsent errors from local storage
        this.loadUnsentErrors();
        
        this.init();
    }
    
    init() {
        console.info('Error Logger initialized with options:', this.options);
        
        // Setup global error handlers
        if (this.options.captureGlobalErrors !== false) {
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
        
        if (this.options.captureUserInteractions) {
            this.trackUserInteractions();
        }
        
        // Try to send any unsent errors on load
        this.sendUnsentErrors();
        
        // Set up interval to retry sending unsent errors
        setInterval(() => this.sendUnsentErrors(), 60000); // Try every minute
    }
    
    setupGlobalErrorHandler() {
        window.addEventListener('error', (event) => {
            const errorData = {
                type: 'uncaught_exception',
                message: event.message,
                filename: event.filename,
                lineno: event.lineno,
                colno: event.colno,
                stack: event.error ? event.error.stack : undefined,
                timestamp: new Date().toISOString(),
                url: window.location.href,
                userAgent: navigator.userAgent
            };
            
            this.logError(errorData);
            
            // Don't prevent default error handling
            return false;
        });
    }
    
    setupPromiseRejectionHandler() {
        window.addEventListener('unhandledrejection', (event) => {
            const errorData = {
                type: 'unhandled_promise_rejection',
                message: event.reason ? (event.reason.message || String(event.reason)) : 'Promise rejected',
                stack: event.reason && event.reason.stack,
                timestamp: new Date().toISOString(),
                url: window.location.href,
                userAgent: navigator.userAgent
            };
            
            this.logError(errorData);
            
            // Don't prevent default rejection handling
            return false;
        });
    }
    
    setupConsoleErrorHandler() {
        const originalConsoleError = console.error;
        console.error = (...args) => {
            // Call original console.error
            originalConsoleError.apply(console, args);
            
            // Log the error
            const errorMessage = args.map(arg => {
                if (arg instanceof Error) {
                    return arg.message;
                } else if (typeof arg === 'object') {
                    try {
                        return JSON.stringify(arg);
                    } catch (e) {
                        return String(arg);
                    }
                } else {
                    return String(arg);
                }
            }).join(' ');
            
            const errorData = {
                type: 'console_error',
                message: errorMessage,
                stack: args[0] instanceof Error ? args[0].stack : undefined,
                timestamp: new Date().toISOString(),
                url: window.location.href,
                userAgent: navigator.userAgent
            };
            
            this.logError(errorData);
        };
    }
    
    setupFetchErrorHandler() {
        const originalFetch = window.fetch;
        window.fetch = async (...args) => {
            try {
                const response = await originalFetch.apply(window, args);
                
                // Check if the response was not OK
                if (!response.ok) {
                    const errorData = {
                        type: 'network_error',
                        message: `Fetch error: ${response.status} ${response.statusText}`,
                        url: typeof args[0] === 'string' ? args[0] : args[0].url,
                        status: response.status,
                        statusText: response.statusText,
                        timestamp: new Date().toISOString(),
                        pageUrl: window.location.href,
                        userAgent: navigator.userAgent
                    };
                    
                    this.logError(errorData);
                }
                
                return response;
            } catch (error) {
                // Catch network errors
                const errorData = {
                    type: 'network_error',
                    message: `Fetch failed: ${error.message}`,
                    url: typeof args[0] === 'string' ? args[0] : (args[0] && args[0].url),
                    stack: error.stack,
                    timestamp: new Date().toISOString(),
                    pageUrl: window.location.href,
                    userAgent: navigator.userAgent
                };
                
                this.logError(errorData);
                
                // Re-throw the error
                throw error;
            }
        };
    }
    
    logError(errorData) {
        // Add session ID
        errorData.sessionId = this.sessionId;
        
        // Add user interaction information if available
        if (this.options.captureUserInteractions && this.lastUserAction) {
            errorData.lastUserAction = this.lastUserAction;
        }
        
        // Send to server
        this.sendToServer(errorData);
        
        // Store locally
        this.storeErrorLocally(errorData);
        
        // Display in console for debugging
        this.displayInConsole(errorData);
        
        return errorData;
    }
    
    sendToServer(payload) {
        fetch(this.options.endpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(payload),
            // Don't let the error sender cause more errors
            credentials: 'same-origin',
            keepalive: true // Allow the request to outlive the page
        })
        .then(response => {
            if (response.ok) {
                // If successfully sent, remove from unsent errors
                this.removeFromUnsentErrors(payload);
            } else {
                console.warn(`Failed to send error log: ${response.status} ${response.statusText}`);
            }
        })
        .catch(error => {
            console.warn('Error sending error log:', error);
            // Keep in unsent errors to try again later
        });
    }
    
    storeErrorLocally(payload) {
        // Add to unsent errors
        this.unsentErrors.push(payload);
        
        // Limit the size of stored errors
        if (this.unsentErrors.length > this.options.maxStoredErrors) {
            this.unsentErrors = this.unsentErrors.slice(-this.options.maxStoredErrors);
        }
        
        // Save to localStorage
        try {
            localStorage.setItem(this.options.storageKey, JSON.stringify(this.unsentErrors));
        } catch (e) {
            console.warn('Could not save errors to localStorage:', e);
        }
    }
    
    removeFromUnsentErrors(payload) {
        // Remove the error from unsent errors by matching timestamp
        const timestamp = payload.timestamp;
        this.unsentErrors = this.unsentErrors.filter(err => err.timestamp !== timestamp);
        
        // Update localStorage
        try {
            localStorage.setItem(this.options.storageKey, JSON.stringify(this.unsentErrors));
        } catch (e) {
            console.warn('Could not update localStorage:', e);
        }
    }
    
    loadUnsentErrors() {
        try {
            const stored = localStorage.getItem(this.options.storageKey);
            if (stored) {
                this.unsentErrors = JSON.parse(stored);
            }
        } catch (e) {
            console.warn('Could not load unsent errors from localStorage:', e);
            this.unsentErrors = [];
        }
    }
    
    sendUnsentErrors() {
        if (this.unsentErrors.length === 0) return;
        
        // Clone the array to avoid modification during iteration
        const errors = [...this.unsentErrors];
        
        errors.forEach(errorData => {
            this.sendToServer(errorData);
        });
    }
    
    displayInConsole(payload) {
        console.groupCollapsed(`%c VisualStruct Error: ${payload.type}`, 'color: #ff5252; font-weight: bold;');
        console.log('Error Message:', payload.message);
        console.log('Timestamp:', payload.timestamp);
        console.log('Full Error Data:', payload);
        console.groupEnd();
    }
    
    getSessionId() {
        // Check if we already have a session ID
        let sessionId = sessionStorage.getItem('vs_error_session_id');
        
        if (!sessionId) {
            // Generate a new session ID
            sessionId = 'vs_' + Math.random().toString(36).substring(2) + '_' + Date.now();
            sessionStorage.setItem('vs_error_session_id', sessionId);
        }
        
        return sessionId;
    }
    
    trackUserInteractions() {
        this.lastUserAction = null;
        
        // Track clicks
        document.addEventListener('click', (event) => {
            const target = event.target;
            this.lastUserAction = {
                type: 'click',
                element: this.describeElement(target),
                timestamp: new Date().toISOString()
            };
        });
        
        // Track form submissions
        document.addEventListener('submit', (event) => {
            const form = event.target;
            this.lastUserAction = {
                type: 'form_submit',
                element: this.describeElement(form),
                formId: form.id || '',
                formAction: form.action || '',
                timestamp: new Date().toISOString()
            };
        });
        
        // Track input changes
        document.addEventListener('change', (event) => {
            const input = event.target;
            this.lastUserAction = {
                type: 'input_change',
                element: this.describeElement(input),
                inputType: input.type || '',
                inputName: input.name || '',
                timestamp: new Date().toISOString()
            };
        });
    }
    
    describeElement(element) {
        if (!element || !element.tagName) return 'unknown';
        
        let description = element.tagName.toLowerCase();
        
        if (element.id) {
            description += `#${element.id}`;
        } else if (element.className && typeof element.className === 'string') {
            description += `.${element.className.replace(/\s+/g, '.')}`;
        }
        
        // Add text content (truncated)
        const text = element.textContent || element.innerText;
        if (text) {
            const truncated = text.trim().substring(0, 20);
            if (truncated.length > 0) {
                description += ` "${truncated}${truncated.length < text.trim().length ? '...' : ''}"`;
            }
        }
        
        return description;
    }
}

// Initialize the error logger
document.addEventListener('DOMContentLoaded', function() {
    window.errorLogger = new ErrorLogger();
});