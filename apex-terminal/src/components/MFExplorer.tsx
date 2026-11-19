import React, { useState } from 'react';
import clsx from 'clsx';
import { TrendingUp, Users, Copy, ExternalLink, Info, Award } from 'lucide-react';

const MF_PORTFOLIOS = [
  {
    name: "Quant Small Cap Direct",
    manager: "Sandeep Tandon",
    returns3y: "45.2%",
    risk: "Very High",
    aum: "₹12,400 Cr",
    topHoldings: ["RELIANCE", "HDFCBANK", "JIOFIN", "IRB"],
    strategy: "Momentum / VLR Framework"
  },
  {
    name: "Parag Parikh Flexi Cap",
    manager: "Rajeev Thakkar",
    returns3y: "28.5%",
    risk: "High",
    aum: "₹54,000 Cr",
    topHoldings: ["HDFCBANK", "BAJFINANCE", "ITC", "MSFT", "GOOGL"],
    strategy: "Value / Skin in the game"
  },
  {
    name: "Nippon India Small Cap",
    manager: "Samir Rachh",
    returns3y: "38.1%",
    risk: "Very High",
    aum: "₹42,000 Cr",
    topHoldings: ["TUBEINVEST", "HDFCBANK", "APARINDS", "KPITTECH"],
    strategy: "Growth at Reasonable Price"
  },
  {
    name: "HDFC Top 100",
    manager: "Rahul Baijal",
    returns3y: "22.4%",
    risk: "Moderate",
    aum: "₹28,000 Cr",
    topHoldings: ["ICICIBANK", "HDFCBANK", "RELIANCE", "INFY", "L&T"],
    strategy: "Blue-chip Focus"
  }
];

const SuperInvestors = [
  {
    name: "Radhakishan Damani",
    netWorth: "₹1.8L Cr",
    keyHoldings: ["DMART", "VSTIND", "TRENT", "UNITEDBREW"],
    description: "Value investor, focus on retail and consumption."
  },
  {
    name: "Rekha Jhunjhunwala",
    netWorth: "₹40K Cr",
    keyHoldings: ["TITAN", "STARHEALTH", "TATA_MOTORS", "METROPOLIS"],
    description: "Growth investor, continues the legacy of Rakesh Jhunjhunwala."
  },
  {
    name: "Mohnish Pabrai",
    netWorth: "₹12K Cr",
    keyHoldings: ["EDELWEISS", "RAIN", "SUNTECK"],
    description: "Classic value investor, cloning strategy expert."
  }
];

const MFExplorer = () => {
  const [activeTab, setActiveTab] = useState('MF');

  return (
    <div className="h-full flex flex-col bg-surface-bg border-l border-border-dark overflow-hidden">
      <div className="p-4 border-b border-border-dark bg-elevated-bg">
        <h2 className="text-sm font-bold text-accent-amber uppercase tracking-widest flex items-center">
          <TrendingUp size={16} className="mr-2" />
          Alpha Discovery
        </h2>
        <p className="text-[10px] text-text-muted mt-1">Copy top institutional and super investor portfolios.</p>
      </div>

      <div className="flex border-b border-border-dark bg-elevated-bg/30">
        <button 
          onClick={() => setActiveTab('MF')}
          className={clsx(
            "flex-1 py-2 text-[10px] font-bold uppercase tracking-tighter transition-colors",
            activeTab === 'MF' ? "text-accent-amber border-b-2 border-b-accent-amber bg-primary-bg" : "text-text-muted hover:text-white"
          )}
        >
          Mutual Funds
        </button>
        <button 
          onClick={() => setActiveTab('SUPER')}
          className={clsx(
            "flex-1 py-2 text-[10px] font-bold uppercase tracking-tighter transition-colors",
            activeTab === 'SUPER' ? "text-accent-amber border-b-2 border-b-accent-amber bg-primary-bg" : "text-text-muted hover:text-white"
          )}
        >
          Super Investors
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-4 scrollbar-thin scrollbar-thumb-border-dark">
        {activeTab === 'MF' && MF_PORTFOLIOS.map((mf, i) => (
          <div key={i} className="bg-primary-bg border border-border-dark rounded-lg p-3 hover:border-accent-amber/50 transition-all group">
            <div className="flex justify-between items-start mb-2">
              <div>
                <h3 className="text-xs font-bold text-text-primary group-hover:text-accent-amber transition-colors">{mf.name}</h3>
                <span className="text-[9px] text-text-muted">Manager: {mf.manager}</span>
              </div>
              <div className="text-right">
                <div className="text-xs font-bold text-gain-green">{mf.returns3y}</div>
                <div className="text-[8px] text-text-muted uppercase">3Y CAGR</div>
              </div>
            </div>

            <div className="flex items-center space-x-2 mb-3">
               <span className={clsx(
                 "px-1.5 py-0.5 rounded-[3px] text-[8px] font-bold uppercase",
                 mf.risk === 'Very High' ? "bg-loss-red/20 text-loss-red" : "bg-accent-amber/20 text-accent-amber"
               )}>
                 {mf.risk} Risk
               </span>
               <span className="text-[9px] text-text-muted">{mf.aum} AUM</span>
            </div>

            <div className="space-y-1 mb-3">
              <div className="text-[9px] text-text-muted font-bold uppercase">Top Holdings:</div>
              <div className="flex flex-wrap gap-1">
                {mf.topHoldings.map(h => (
                  <span key={h} className="bg-surface-bg border border-border-dark px-1.5 py-0.5 rounded text-[9px] text-text-secondary">{h}</span>
                ))}
              </div>
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-border-dark/30">
              <div className="flex items-center text-[9px] text-text-muted">
                <Info size={10} className="mr-1" />
                {mf.strategy}
              </div>
              <button className="flex items-center space-x-1 bg-accent-amber/10 hover:bg-accent-amber text-accent-amber hover:text-black px-2 py-1 rounded transition-all text-[9px] font-bold uppercase">
                <Copy size={10} />
                <span>Clone</span>
              </button>
            </div>
          </div>
        ))}

        {activeTab === 'SUPER' && SuperInvestors.map((investor, i) => (
          <div key={i} className="bg-primary-bg border border-border-dark rounded-lg p-3 hover:border-gain-green/50 transition-all group">
            <div className="flex justify-between items-center mb-3">
              <div className="flex items-center space-x-2">
                <Award size={14} className="text-accent-amber" />
                <h3 className="text-xs font-bold text-text-primary group-hover:text-gain-green transition-colors">{investor.name}</h3>
              </div>
              <div className="text-[9px] font-bold text-gain-green bg-gain-green/10 px-1.5 py-0.5 rounded">
                {investor.netWorth}
              </div>
            </div>

            <p className="text-[10px] text-text-muted mb-3 leading-relaxed">
              {investor.description}
            </p>

            <div className="space-y-1 mb-3">
              <div className="text-[9px] text-text-muted font-bold uppercase">Public Holdings:</div>
              <div className="flex flex-wrap gap-1">
                {investor.keyHoldings.map(h => (
                  <span key={h} className="bg-surface-bg border border-border-dark px-1.5 py-0.5 rounded text-[9px] text-text-secondary">{h}</span>
                ))}
              </div>
            </div>

            <button className="w-full mt-2 flex items-center justify-center space-x-1 bg-gain-green/10 hover:bg-gain-green text-gain-green hover:text-black px-3 py-1.5 rounded transition-all text-[9px] font-bold uppercase">
              <ExternalLink size={10} />
              <span>View Full Portfolio</span>
            </button>
          </div>
        ))}
      </div>
      
      <div className="p-3 bg-elevated-bg/50 border-t border-border-dark text-center">
        <button className="text-[9px] font-bold text-accent-amber hover:underline flex items-center justify-center mx-auto">
          <Users size={12} className="mr-1.5" />
          JOIN THE ALPHA CLONE COMMUNITY
        </button>
      </div>
    </div>
  );
};

export default MFExplorer;
