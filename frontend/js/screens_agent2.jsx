/* ============================================================
   ApexTrade — Specialist Agent Workspaces (Flow + Macro Analyst) + composer
   No backend/model connected yet — flow/gamma/macro reads are
   placeholders until the agent is wired up.
   ============================================================ */

function FlowWorkspace({ agent }) {
  return (
    <div className="grid" style={{ gridTemplateColumns: "1.5fr 1fr", alignItems: "start" }}>
      <div className="col" style={{ gap: 14 }}>
        <Panel className="solid" title="Unusual Options Activity" sub="Live Scanner" right={<Pill>NOT CONNECTED</Pill>} bodyStyle={{ padding: 0 }}>
          <EmptyState text="No live options-flow feed connected." />
        </Panel>
        <Panel className="solid" title="Gamma Exposure by Strike" sub="Dealer GEX">
          <EmptyState sm text="Not available." />
        </Panel>
      </div>
      <div className="col" style={{ gap: 14 }}>
        <Panel className="solid" title="Dealer Positioning" sub="Net">
          <EmptyState sm text="Not available." />
        </Panel>
        <Panel className="solid" title="Volatility Surface" sub="IV by strike × expiry">
          <EmptyState sm text="Not available." />
        </Panel>
        <Panel className="solid" title="Dark Pool Prints" sub="Block" bodyStyle={{ padding: 0 }}>
          <EmptyState sm text="Not available." />
        </Panel>
      </div>
    </div>
  );
}

function MacroWorkspace({ agent }) {
  return (
    <div className="grid" style={{ gridTemplateColumns: "1.4fr 1fr", alignItems: "start" }}>
      <div className="col" style={{ gap: 14 }}>
        <Panel className="solid" title="Economic Calendar" sub="This Week" right={<Pill>NOT CONNECTED</Pill>} bodyStyle={{ padding: 0 }}>
          <EmptyState text="No market data or calendar feed connected." />
        </Panel>
        <Panel className="solid" title="Sector Rotation" sub="1-Day Heat">
          <EmptyState sm text="Not available." />
        </Panel>
      </div>
      <div className="col" style={{ gap: 14 }}>
        <Panel className="solid" title="Earnings Intelligence" sub="Upcoming" bodyStyle={{ padding: 0 }}>
          <EmptyState sm text="Not available." />
        </Panel>
        <Panel className="solid" title="Federal Reserve Monitor" sub="Rate Path">
          <EmptyState sm text="Not available." />
        </Panel>
        <Panel className="solid" title="Market Regime" sub="Detected">
          <EmptyState sm text="Not detected." />
        </Panel>
      </div>
    </div>
  );
}

/* ============================================================
   AgentDetail — composer
   ============================================================ */
function AgentDetail({ agents, openId, setOpenId, onRename, goWorkspace }) {
  const agent = agents.find(a => a.id === openId) || agents[0];
  const Body = { news: NewsWorkspace, tech: TechWorkspace, flow: FlowWorkspace, macro: MacroWorkspace, alpha: NewsWorkspace, sigma: TechWorkspace, titan: FlowWorkspace, omega: MacroWorkspace }[agent.id] || NewsWorkspace;
  return (
    <div className="page enter" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <AgentTabs agents={agents} openId={openId} setOpenId={setOpenId} goWorkspace={goWorkspace} />
      <AgentHero agent={agent} onRename={onRename} goWorkspace={goWorkspace} />
      <Body agent={agent} />
    </div>
  );
}

Object.assign(window, { FlowWorkspace, MacroWorkspace, TitanWorkspace: FlowWorkspace, OmegaWorkspace: MacroWorkspace, AgentDetail });
