// DOM Elements
const appIdInput = document.getElementById('appId');
const searchBtn = document.getElementById('searchBtn');
const loadingDiv = document.getElementById('loading');
const resultsDiv = document.getElementById('results');
const noResultsDiv = document.getElementById('no-results');
const errorMessageDiv = document.getElementById('error-message');
const itemsList = document.getElementById('items-list');
const itemCountSpan = document.getElementById('item-count');
const paginationDiv = document.getElementById('pagination');
const prevBtn = document.getElementById('prevBtn');
const nextBtn = document.getElementById('nextBtn');
const pageInfo = document.getElementById('pageInfo');

// Pagination state (server-side pagination)
let allItems = window.initialItems || [];
let currentAppId = window.currentAppId || null;
let totalCount = window.totalCount || 0;
let currentPage = window.currentPage || 1;
let totalPages = window.totalPages || 1;
const ITEMS_PER_PAGE = 10;

// Event Listeners
searchBtn.addEventListener('click', handleSearch);
appIdInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        handleSearch();
    }
});
prevBtn.addEventListener('click', previousPage);
nextBtn.addEventListener('click', nextPage);

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    if (allItems.length > 0) {
        // If items were passed from server, display them
        displayCurrentPage();
    } else {
        noResultsDiv.classList.remove('hidden');
    }
});

/**
 * Handle search button click
 */
async function handleSearch() {
    const appId = appIdInput.value.trim();
    
    // Clear previous messages
    clearMessages();
    
    if (!appId) {
        showError('Please enter a Steam App ID');
        return;
    }
    
    if (isNaN(appId) || parseInt(appId) <= 0) {
        showError('App ID must be a positive number');
        return;
    }
    
    // Redirect to new URL structure
    window.location.href = `/${appId}/`;
}

/**
 * Slugify text for URL
 */
function slugify(text) {
    return String(text)
        .toLowerCase()
        .replace(/[^\w\s-]/g, '')
        .replace(/[-\s]+/g, '-')
        .replace(/^-+|-+$/g, '');
}

/**
 * Display current page of items (client-side rendering of server-paginated data)
 */
function displayCurrentPage() {
    itemCountSpan.textContent = totalCount;
    
    // Render all items from current page
    itemsList.innerHTML = '';
    allItems.forEach((item, index) => {
        const itemElement = createMarketListingRow(item);
        itemsList.appendChild(itemElement);
        itemElement.style.animationDelay = `${index * 0.02}s`;
    });
    
    // Update pagination controls (already set by server, but update for consistency)
    pageInfo.textContent = `Page ${currentPage} of ${totalPages}`;
    prevBtn.disabled = currentPage <= 1;
    nextBtn.disabled = currentPage >= totalPages;
    
    if (totalPages > 1) {
        paginationDiv.classList.remove('hidden');
    } else {
        paginationDiv.classList.add('hidden');
    }
    
    resultsDiv.classList.remove('hidden');
    noResultsDiv.classList.add('hidden');
}

/**
 * Go to previous page (server-side pagination)
 */
function previousPage() {
    if (currentPage > 1) {
        window.location.href = `/${currentAppId}/?page=${currentPage - 1}`;
    }
}

/**
 * Go to next page (server-side pagination)
 */
function nextPage() {
    if (currentPage < totalPages) {
        window.location.href = `/${currentAppId}/?page=${currentPage + 1}`;
    }
}

/**
 * Create a market listing row element (Steam Community Market style)
 */
function createMarketListingRow(item) {
    // Create link wrapper (Steam style)
    const link = document.createElement('a');
    link.className = 'market_listing_row_link';
    link.href = `/${currentAppId}/${slugify(item.name || item.market_hash_name || item.classid)}`;
    
    // Create row container
    const row = document.createElement('div');
    row.className = 'market_listing_row';
    
    // Image
    const img = document.createElement('img');
    img.className = 'market_listing_item_img';
    img.src = `https://community.akamai.steamstatic.com/economy/image/${item.icon_url_large || item.icon_url}`;
    img.alt = item.name;
    img.style.borderColor = `#${item.name_color || 'ffffff'}`;
    img.style.backgroundColor = `#${item.background_color || '1a1a1a'}`;
    
    // Name block
    const nameBlock = document.createElement('div');
    nameBlock.className = 'market_listing_item_name_block';
    
    const name = document.createElement('span');
    name.className = 'market_listing_item_name';
    name.style.color = `#${item.name_color || 'ffffff'}`;
    name.textContent = item.name || 'Unknown Item';
    
    const gameName = document.createElement('span');
    gameName.className = 'market_listing_game_name';
    gameName.textContent = item.market_hash_name || item.type || '';
    
    nameBlock.appendChild(name);
    nameBlock.appendChild(document.createElement('br'));
    nameBlock.appendChild(gameName);
    
    // Assemble row
    row.appendChild(img);
    row.appendChild(nameBlock);
    link.appendChild(row);
    
    return link;
    
    // OLD CODE - keep for now but don't use
    const quantityContainer_old = document.createElement('div');
    quantityContainer_old.className = 'market-item-quantity';
    
    const quantityLabel_old = document.createElement('div');
    quantityLabel_old.className = 'market-quantity-label';
    quantityLabel_old.textContent = 'Listings';
    quantityContainer_old.appendChild(quantityLabel_old);
    
    const quantityValue_old = document.createElement('div');
    quantityValue_old.className = 'market-quantity-value';
    quantityValue_old.textContent = '0';  // Would come from separate API call in real scenario
    quantityContainer_old.appendChild(quantityValue_old);
    
    // Price
    const priceContainer = document.createElement('div');
    priceContainer.className = 'market-item-price';
    
    const priceLabel = document.createElement('div');
    priceLabel.className = 'market-price-label';
    priceLabel.textContent = 'Starting at:';
    // OLD CODE - removed, already returned above
}

/**
 * Format price with currency
 */
function formatPriceCurrency(priceInCents, currency) {
    const currencySymbols = {
        'USD': '$',
        'EUR': '€',
        'GBP': '£',
        'JPY': '¥',
        'RUB': '₽',
        'CNY': '¥',
        'INR': '₹',
        'KRW': '₩',
        'SEK': 'kr',
        'NOK': 'kr',
        'DKK': 'kr'
    };
    
    const symbol = currencySymbols[currency] || currency;
    
    // Format large numbers (JPY, KRW, etc. don't use decimals)
    if (['JPY', 'KRW', 'RUB', 'CLP', 'INR', 'VND', 'IDR', 'THB', 'PHP'].includes(currency)) {
        return `${symbol}${priceInCents.toLocaleString()}`;
    }
    
    // Standard currency with cents
    return `${symbol}${(priceInCents / 100).toFixed(2)}`;
}

/**
 * Show loading state
 */
function showLoading() {
    loadingDiv.classList.remove('hidden');
    resultsDiv.classList.add('hidden');
    noResultsDiv.classList.add('hidden');
}

/**
 * Hide loading state
 */
function hideLoading() {
    loadingDiv.classList.add('hidden');
}

/**
 * Show error message
 */
function showError(message) {
    errorMessageDiv.textContent = message;
    resultsDiv.classList.add('hidden');
    noResultsDiv.classList.add('hidden');
}

/**
 * Show no results message
 */
function showNoResults() {
    noResultsDiv.classList.remove('hidden');
    resultsDiv.classList.add('hidden');
}

/**
 * Clear all messages
 */
function clearMessages() {
    errorMessageDiv.textContent = '';
    resultsDiv.classList.add('hidden');
    noResultsDiv.classList.add('hidden');
}
