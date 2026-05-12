package binance

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io"
	"math/rand"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/goccy/go-json"
	"github.com/shopspring/decimal"
)

const (
	baseURLSpot    = "https://api.binance.com"
	baseURLFutures = "https://fapi.binance.com"
	testnetSpot    = "https://testnet.binance.vision"
	testnetFutures = "https://testnet.binancefuture.com"
)

type Client struct {
	apiKey        string
	secretKey     string
	httpClient    *http.Client
	baseURL       string
	futuresURL    string
	useTestnet    bool
	rateLimiter   *RateLimiter
	mu            sync.Mutex
}

type RateLimiter struct {
	mu          sync.Mutex
	weights     map[string][]time.Time
	maxWeights  map[string]int
}

func NewRateLimiter() *RateLimiter {
	return &RateLimiter{
		weights:    make(map[string][]time.Time),
		maxWeights: map[string]int{
			"spot":    6000,
			"futures": 2400,
		},
	}
}

func (rl *RateLimiter) Allow(endpoint string, weight int) bool {
	rl.mu.Lock()
	defer rl.mu.Unlock()

	key := endpoint
	window := time.Now().Add(-time.Minute)
	times := rl.weights[key]
	var valid []time.Time
	for _, t := range times {
		if t.After(window) {
			valid = append(valid, t)
		}
	}

	total := 0
	for _, t := range valid {
		_ = t
	}

	if len(valid) > 0 {
		if total+weight > rl.maxWeights[key] {
			return false
		}
	} else {
		if weight > rl.maxWeights[key] {
			return false
		}
	}

	rl.weights[key] = append(valid, time.Now())
	return true
}

func (rl *RateLimiter) Wait(endpoint string, weight int) {
	for {
		if rl.Allow(endpoint, weight) {
			return
		}
		time.Sleep(200 * time.Millisecond)
	}
}

func NewClient(apiKey, secretKey string, testnet bool) *Client {
	base := baseURLSpot
	futures := baseURLFutures
	if testnet {
		base = testnetSpot
		futures = testnetFutures
	}
	return &Client{
		apiKey:     apiKey,
		secretKey: secretKey,
		httpClient: &http.Client{
			Timeout: 10 * time.Second,
			Transport: &http.Transport{
				MaxIdleConns:        100,
				MaxIdleConnsPerHost: 20,
				IdleConnTimeout:     90 * time.Second,
			},
		},
		baseURL:    base,
		futuresURL: futures,
		useTestnet: testnet,
		rateLimiter: NewRateLimiter(),
	}
}

func (c *Client) Sign(params string) string {
	h := hmac.New(sha256.New, []byte(c.secretKey))
	h.Write([]byte(params))
	return hex.EncodeToString(h.Sum(nil))
}

func (c *Client) SignedRequest(method, endpoint string, params map[string]string, recvWindow int) ([]byte, error) {
	pairs := make([]string, 0, len(params)+2)
	for k, v := range params {
		pairs = append(pairs, k+"="+v)
	}
	pairs = append(pairs, "timestamp="+strconv.FormatInt(time.Now().UnixMilli(), 10))
	if recvWindow > 0 {
		pairs = append(pairs, "recvWindow="+strconv.Itoa(recvWindow))
	}
	queryStr := strings.Join(pairs, "&")
	sig := c.Sign(queryStr)
	fullURL := c.baseURL + endpoint + "?" + queryStr + "&signature=" + sig

	body := bytes.NewReader([]byte{})
	if method == http.MethodPost || method == http.MethodPut || method == http.MethodDelete {
		body = bytes.NewReader([]byte(queryStr))
	}

	req, err := http.NewRequest(method, fullURL, body)
	if err != nil {
		return nil, err
	}
	req.Header.Set("X-MBX-APIKEY", c.apiKey)
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")

	c.mu.Lock()
	resp, err := c.httpClient.Do(req)
	c.mu.Unlock()
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	data, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, err
	}

	if resp.StatusCode != http.StatusOK {
		var errResp map[string]interface{}
		if json.Unmarshal(data, &errResp) == nil {
			if msg, ok := errResp["msg"].(string); ok {
				return nil, fmt.Errorf("binance error %d: %s", resp.StatusCode, msg)
			}
		}
		return nil, fmt.Errorf("binance http error: %d body: %s", resp.StatusCode, string(data))
	}

	return data, nil
}

func (c *Client) PublicRequest(endpoint string, params map[string]string) ([]byte, error) {
	url := c.baseURL + endpoint
	if len(params) > 0 {
		pairs := make([]string, 0, len(params))
		for k, v := range params {
			pairs = append(pairs, k+"="+v)
		}
		url += "?" + strings.Join(pairs, "&")
	}

	req, err := http.NewRequest(http.MethodGet, url, nil)
	if err != nil {
		return nil, err
	}

	resp, err := c.httpClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	data, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, err
	}

	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("public request failed %d: %s", resp.StatusCode, string(data))
	}

	return data, nil
}

type ExchangeInfo struct {
	Timezone   string      `json:"timezone"`
	ServerTime int64       `json:"serverTime"`
	Symbols    []SymbolInfo `json:"symbols"`
}

type SymbolInfo struct {
	Symbol         string    `json:"symbol"`
	Status         string    `json:"status"`
	BaseAsset      string    `json:"baseAsset"`
	QuoteAsset     string    `json:"quoteAsset"`
	Filters        []Filter  `json:"filters"`
}

type Filter struct {
	FilterType string `json:"filterType"`
	MinQty     string `json:"minQty,omitempty"`
	MaxQty     string `json:"maxQty,omitempty"`
	StepSize   string `json:"stepSize,omitempty"`
	TickSize   string `json:"tickSize,omitempty"`
	MinNotional string `json:"minNotional,omitempty"`
}

func (c *Client) GetExchangeInfo() (*ExchangeInfo, error) {
	data, err := c.PublicRequest("/api/v3/exchangeInfo", nil)
	if err != nil {
		return nil, err
	}
	var info ExchangeInfo
	if err := json.Unmarshal(data, &info); err != nil {
		return nil, err
	}
	return &info, nil
}

func (c *Client) GetKlines(symbol string, interval string, limit int) ([]Kline, error) {
	params := map[string]string{
		"symbol":   symbol,
		"interval": interval,
		"limit":    strconv.Itoa(limit),
	}
	data, err := c.PublicRequest("/api/v3/klines", params)
	if err != nil {
		return nil, err
	}
	var raw [][]interface{}
	if err := json.Unmarshal(data, &raw); err != nil {
		return nil, err
	}
	klines := make([]Kline, 0, len(raw))
	for _, r := range raw {
		o, _ := decimal.NewFromString(fmt.Sprintf("%v", r[1]))
		h, _ := decimal.NewFromString(fmt.Sprintf("%v", r[2]))
		l, _ := decimal.NewFromString(fmt.Sprintf("%v", r[3]))
		c_, _ := decimal.NewFromString(fmt.Sprintf("%v", r[4]))
		v, _ := decimal.NewFromString(fmt.Sprintf("%v", r[5]))
		klines = append(klines, Kline{
			OpenTime:  toInt64(r[0]),
			Open:      o, High: h, Low: l, Close: c_,
			Volume:    v,
			CloseTime: toInt64(r[6]),
		})
	}
	return klines, nil
}

type Kline struct {
	OpenTime  int64
	Open      decimal.Decimal
	High      decimal.Decimal
	Low       decimal.Decimal
	Close     decimal.Decimal
	Volume    decimal.Decimal
	CloseTime int64
}

func (c *Client) GetDepth(symbol string, limit int) (*DepthResp, error) {
	params := map[string]string{
		"symbol": symbol,
		"limit":  strconv.Itoa(limit),
	}
	data, err := c.PublicRequest("/api/v3/depth", params)
	if err != nil {
		return nil, err
	}
	var resp DepthResp
	if err := json.Unmarshal(data, &resp); err != nil {
		return nil, err
	}
	return &resp, nil
}

type DepthResp struct {
	LastUpdateID int64     `json:"lastUpdateId"`
	Bids         [][]string `json:"bids"`
	Asks         [][]string `json:"asks"`
}

type NewOrderParams struct {
	Symbol        string
	Side          string
	Type          string
	Quantity      string
	Price         string
	StopPrice     string
	TimeInForce   string
	NewClientID   string
	RecvWindow    int
	TrailingDelta int
}

func (c *Client) NewOrder(p NewOrderParams) (*OrderResp, error) {
	params := map[string]string{
		"symbol":   p.Symbol,
		"side":     p.Side,
		"type":     p.Type,
		"quantity": p.Quantity,
	}
	if p.Price != "" {
		params["price"] = p.Price
	}
	if p.StopPrice != "" {
		params["stopPrice"] = p.StopPrice
	}
	if p.TimeInForce != "" {
		params["timeInForce"] = p.TimeInForce
	}
	if p.NewClientID != "" {
		params["newClientOrderId"] = p.NewClientID
	}
	if p.TrailingDelta > 0 {
		params["trailingDelta"] = strconv.Itoa(p.TrailingDelta)
	}

	data, err := c.SignedRequest(http.MethodPost, "/api/v3/order", params, p.RecvWindow)
	if err != nil {
		return nil, err
	}
	var resp OrderResp
	if err := json.Unmarshal(data, &resp); err != nil {
		return nil, err
	}
	return &resp, nil
}

type OrderResp struct {
	OrderID        int64   `json:"orderId"`
	ClientOrderID  string  `json:"clientOrderId"`
	Symbol         string  `json:"symbol"`
	Side           string  `json:"side"`
	Type           string  `json:"type"`
	Status         string  `json:"status"`
	OrigQty        string  `json:"origQty"`
	ExecutedQty    string  `json:"executedQty"`
	Price          string  `json:"price"`
	StopPrice      string  `json:"stopPrice"`
	AvgPrice       string  `json:"avgPrice"`
	TimeInForce    string  `json:"timeInForce"`
	TransactTime   int64   `json:"transactTime"`
}

func (c *Client) CancelOrder(symbol, clientOrderID string, recvWindow int) error {
	params := map[string]string{
		"symbol":         symbol,
		"origClientOrderId": clientOrderID,
	}
	_, err := c.SignedRequest(http.MethodDelete, "/api/v3/order", params, recvWindow)
	return err
}

func (c *Client) GetOrder(symbol, clientOrderID string) (*OrderResp, error) {
	params := map[string]string{
		"symbol":         symbol,
		"origClientOrderId": clientOrderID,
	}
	data, err := c.SignedRequest(http.MethodGet, "/api/v3/order", params, 0)
	if err != nil {
		return nil, err
	}
	var resp OrderResp
	if err := json.Unmarshal(data, &resp); err != nil {
		return nil, err
	}
	return &resp, nil
}

func (c *Client) GetOpenOrders() ([]OrderResp, error) {
	data, err := c.SignedRequest(http.MethodGet, "/api/v3/openOrders", nil, 0)
	if err != nil {
		return nil, err
	}
	var resp []OrderResp
	if err := json.Unmarshal(data, &resp); err != nil {
		return nil, err
	}
	return resp, nil
}

func (c *Client) NewOCO(params *OCOParams) (*OCOResp, error) {
	p := map[string]string{
		"symbol":      params.Symbol,
		"side":        params.Side,
		"quantity":    params.Quantity,
		"listClientOrderId": params.ClientOrderID,
		"aboveType":   params.AboveType,
		"belowType":   params.BelowType,
	}
	if params.AbovePrice != ""       { p["abovePrice"] = params.AbovePrice }
	if params.AboveStopPrice != ""    { p["aboveStopPrice"] = params.AboveStopPrice }
	if params.BelowPrice != ""        { p["belowPrice"] = params.BelowPrice }
	if params.BelowStopPrice != ""    { p["belowStopPrice"] = params.BelowStopPrice }
	if params.AboveTrailing != 0     { p["aboveTrailingDelta"] = strconv.Itoa(params.AboveTrailing) }
	if params.BelowTrailing != 0     { p["belowTrailingDelta"] = strconv.Itoa(params.BelowTrailing) }
	if params.TimeInForce != ""       { p["aboveTimeInForce"] = params.TimeInForce }
	if params.ClientOrderID != ""  { p["aboveClientOrderId"] = params.ClientOrderID }
	if params.BelowClientID != ""     { p["belowClientOrderId"] = params.BelowClientID }

	data, err := c.SignedRequest(http.MethodPost, "/api/v3/orderList/oco", p, params.RecvWindow)
	if err != nil {
		return nil, err
	}
	var resp OCOResp
	if err := json.Unmarshal(data, &resp); err != nil {
		return nil, err
	}
	return &resp, nil
}

type OCOParams struct {
	Symbol         string
	Side           string
	Quantity       string
	ClientOrderID  string
	AboveType      string
	AbovePrice     string
	AboveStopPrice string
	AboveTrailing  int
	AboveClientID  string
	BelowType      string
	BelowPrice     string
	BelowStopPrice string
	BelowTrailing  int
	BelowClientID  string
	TimeInForce    string
	RecvWindow     int
}

type OCOResp struct {
	OrderListID    int64         `json:"orderListId"`
	ContingencyType string       `json:"contingencyType"`
	ListStatusType  string       `json:"listStatusType"`
	ListOrderStatus string       `json:"listOrderStatus"`
	ClientOrderID  string        `json:"listClientOrderId"`
	TransactionTime int64        `json:"transactionTime"`
	Symbol         string        `json:"symbol"`
	Orders         []OCOOrder    `json:"orders"`
}

type OCOOrder struct {
	OrderID     int64  `json:"orderId"`
	ClientOrderID string `json:"clientOrderId"`
	Side        string `json:"side"`
	Type        string `json:"type"`
}

func (c *Client) NewTWAP(symbol, side string, quantity float64, duration int, limitPrice string) (*TWAPResp, error) {
	params := map[string]string{
		"symbol":    symbol,
		"side":      side,
		"quantity":  strconv.FormatFloat(quantity, 'f', 8, 64),
		"duration": strconv.Itoa(duration),
		"clientAlgoId": fmt.Sprintf("twap_%d", time.Now().UnixNano()),
	}
	if limitPrice != "" {
		params["limitPrice"] = limitPrice
	}
	data, err := c.SignedRequest(http.MethodPost, "/sapi/v1/algo/spot/newOrderTwap", params, 0)
	if err != nil {
		return nil, err
	}
	var resp TWAPResp
	if err := json.Unmarshal(data, &resp); err != nil {
		return nil, err
	}
	return &resp, nil
}

type TWAPResp struct {
	ClientAlgoID string `json:"clientAlgoId"`
	Success      bool   `json:"success"`
	AvgPrice     string `json:"avgExecutionPrice"`
	TotalQty     string `json:"totalQty"`
}

func (c *Client) GetAccount() (*AccountResp, error) {
	data, err := c.SignedRequest(http.MethodGet, "/api/v3/account", nil, 0)
	if err != nil {
		return nil, err
	}
	var resp AccountResp
	if err := json.Unmarshal(data, &resp); err != nil {
		return nil, err
	}
	return &resp, nil
}

type AccountResp struct {
	Balances []BalanceItem `json:"balances"`
	UpdateTime int64       `json:"updateTime"`
}

type BalanceItem struct {
	Asset  string `json:"asset"`
	Free   string `json:"free"`
	Locked string `json:"locked"`
}

func toInt64(v interface{}) int64 {
	switch n := v.(type) {
	case float64:
		return int64(n)
	case int:
		return int64(n)
	case int64:
		return n
	case string:
		i, _ := strconv.ParseInt(n, 10, 64)
		return i
	}
	return 0
}

func GenerateClientOrderID(prefix string) string {
	return fmt.Sprintf("%s_%d_%d", prefix, time.Now().UnixMilli(), rand.Intn(99999))
}

func (c *Client) StartUserStream() (string, error) {
	data, err := c.SignedRequest(http.MethodPost, "/api/v3/userDataStream", nil, 5000)
	if err != nil {
		return "", err
	}
	var resp struct {
		ListenKey string `json:"listenKey"`
	}
	if err := json.Unmarshal(data, &resp); err != nil {
		return "", err
	}
	return resp.ListenKey, nil
}

func (c *Client) KeepAliveUserStream(listenKey string) error {
	data, err := c.SignedRequest(http.MethodPut, "/api/v3/userDataStream", map[string]string{"listenKey": listenKey}, 5000)
	if err != nil {
		return err
	}
	var resp struct {
		ListenKey string `json:"listenKey"`
	}
	return json.Unmarshal(data, &resp)
}