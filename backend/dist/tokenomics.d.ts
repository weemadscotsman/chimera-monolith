export declare const TOKENOMICS: {
    readonly TOTAL_SUPPLY: 6942000000;
    readonly STARTING_BALANCE: 0;
    readonly PERSONAL_CAP: 25000;
    readonly SOFT_FLOOR: 5;
    readonly BASE_POST_COST: 1;
    readonly SPACE_CREATE_COST: 250;
    readonly SPACE_RENAME_COST: 50;
    readonly PIN_POST_COST: 3;
    readonly MAX_SPACE_MEMBERS: 5000;
};
export declare function calculatePostCost(activeAgents24h: number): number;
