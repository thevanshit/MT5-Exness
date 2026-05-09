package websocket

import (
	"encoding/json"
	"net/http"
	"sync"
	"time"

	"github.com/gorilla/websocket"
	"github.com/mt5-exness/backend/internal/logger"
	"github.com/mt5-exness/backend/internal/types"
)

type Server struct {
	hub  *Hub
	addr string
	mux  *http.ServeMux
}

type Hub struct {
	clients    map[*Client]bool
	broadcast  chan []byte
	register   chan *Client
	unregister chan *Client
	stop       chan struct{}
	mu         sync.Mutex
	symbolSubs map[string]map[*Client]bool
}

type Client struct {
	hub     *Hub
	conn    *websocket.Conn
	send    chan []byte
	addr    string
	mu      sync.RWMutex
	symbols map[string]bool
}

func NewServer(addr string) *Server {
	hub := NewHub()
	mux := http.NewServeMux()
	srv := &Server{hub: hub, addr: addr, mux: mux}
	mux.HandleFunc("/ws", srv.HandleWS)
	mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte(`{"status":"ok"}`))
	})
	return srv
}

func NewHub() *Hub {
	return &Hub{
		clients:    make(map[*Client]bool),
		broadcast:  make(chan []byte, 1000),
		register:   make(chan *Client, 100),
		unregister: make(chan *Client, 100),
		stop:       make(chan struct{}),
		symbolSubs: make(map[string]map[*Client]bool),
	}
}

func (h *Hub) Run() {
	for {
		select {
		case client := <-h.register:
			h.mu.Lock()
			h.clients[client] = true
			h.mu.Unlock()
			logger.Debug().Str("addr", client.addr).Msg("ws client connected")
		case client := <-h.unregister:
			h.mu.Lock()
			if _, ok := h.clients[client]; ok {
				delete(h.clients, client)
				close(client.send)
				h.removeClient(client)
			}
			h.mu.Unlock()
		case msg := <-h.broadcast:
			h.mu.Lock()
			for client := range h.clients {
				select {
				case client.send <- msg:
				default:
					close(client.send)
					delete(h.clients, client)
				}
			}
			h.mu.Unlock()
		case <-h.stop:
			logger.Info().Msg("hub stopped")
			return
		}
	}
}

func (h *Hub) Stop() {
	h.mu.Lock()
	defer h.mu.Unlock()
	for client := range h.clients {
		close(client.send)
		delete(h.clients, client)
	}
	h.symbolSubs = nil
}

func (h *Hub) removeClient(c *Client) {
	c.mu.RLock()
	defer c.mu.RUnlock()
	for sym := range c.symbols {
		if subs, ok := h.symbolSubs[sym]; ok {
			delete(subs, c)
		}
	}
}

func (h *Hub) Broadcast(msg []byte) {
	h.mu.Lock()
	defer h.mu.Unlock()
	for client := range h.clients {
		select {
		case client.send <- msg:
		default:
		}
	}
}

func (h *Hub) BroadcastToSymbol(symbol string, msg []byte) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if subs, ok := h.symbolSubs[symbol]; ok {
		for client := range subs {
			select {
			case client.send <- msg:
			default:
			}
		}
	}
}

func (h *Hub) Subscribe(client *Client, symbol string) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if _, ok := h.symbolSubs[symbol]; !ok {
		h.symbolSubs[symbol] = make(map[*Client]bool)
	}
	h.symbolSubs[symbol][client] = true
	client.mu.Lock()
	client.symbols[symbol] = true
	client.mu.Unlock()
}

func (h *Hub) Unsubscribe(client *Client, symbol string) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if subs, ok := h.symbolSubs[symbol]; ok {
		delete(subs, client)
	}
	client.mu.Lock()
	delete(client.symbols, symbol)
	client.mu.Unlock()
}

func (s *Server) Start() {
	go s.hub.Run()
}

func (s *Server) HandleWS(w http.ResponseWriter, r *http.Request) {
	upgrader := websocket.Upgrader{
		ReadBufferSize:  4096,
		WriteBufferSize: 4096,
		CheckOrigin: func(r *http.Request) bool { return true },
	}
	conn, err := upgrader.Upgrade(w, r, nil)
	if err != nil {
		logger.Error().Err(err).Msg("ws upgrade failed")
		return
	}

	client := &Client{
		hub:     s.hub,
		conn:    conn,
		send:    make(chan []byte, 256),
		addr:    r.RemoteAddr,
		symbols: make(map[string]bool),
	}
	s.hub.register <- client
	go s.writePump(client)
	go s.readPump(client)
}

func (s *Server) writePump(c *Client) {
	ticker := time.NewTicker(54 * time.Second)
	defer func() { ticker.Stop(); c.conn.Close() }()

	for {
		select {
		case msg, ok := <-c.send:
			c.conn.SetWriteDeadline(time.Now().Add(10 * time.Second))
			if !ok {
				c.conn.WriteMessage(websocket.CloseMessage, []byte{})
				return
			}
			if err := c.conn.WriteMessage(websocket.TextMessage, msg); err != nil {
				return
			}
		case <-ticker.C:
			c.conn.SetWriteDeadline(time.Now().Add(10 * time.Second))
			if err := c.conn.WriteMessage(websocket.PingMessage, nil); err != nil {
				return
			}
		}
	}
}

func (s *Server) readPump(c *Client) {
	defer func() { c.hub.unregister <- c; c.conn.Close() }()

	c.conn.SetReadLimit(65536)
	c.conn.SetReadDeadline(time.Now().Add(60 * time.Second))
	c.conn.SetPongHandler(func(string) error {
		c.conn.SetReadDeadline(time.Now().Add(60 * time.Second))
		return nil
	})

	for {
		_, data, err := c.conn.ReadMessage()
		if err != nil {
			break
		}
		var req struct {
			Type    string   `json:"type"`
			Symbol  string   `json:"symbol"`
			Symbols []string `json:"symbols"`
		}
		if json.Unmarshal(data, &req) == nil {
			switch req.Type {
			case "subscribe":
				if req.Symbol != "" {
					s.hub.Subscribe(c, req.Symbol)
				}
				for _, sym := range req.Symbols {
					s.hub.Subscribe(c, sym)
				}
			case "unsubscribe":
				if req.Symbol != "" {
					s.hub.Unsubscribe(c, req.Symbol)
				}
				for _, sym := range req.Symbols {
					s.hub.Unsubscribe(c, sym)
				}
			}
		}
	}
}

func (s *Server) Hub() *Hub { return s.hub }

func (s *Server) SendToSymbol(symbol string, msg *types.WSMessage) {
	data, _ := json.Marshal(msg)
	s.hub.BroadcastToSymbol(symbol, data)
}

func (s *Server) Broadcast(msg *types.WSMessage) {
	data, _ := json.Marshal(msg)
	s.hub.Broadcast(data)
}